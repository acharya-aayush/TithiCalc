# tithi_calculator.py
# Requires: pip install pyephem pytz

import ephem
import math
from datetime import datetime, timedelta
import pytz

TITHI_NAMES = [
    "Pratipada (1)", "Dvitiya (2)", "Tritiya (3)", "Chaturthi (4)", "Panchami (5)",
    "Shashthi (6)", "Saptami (7)", "Ashtami (8)", "Navami (9)", "Dashami (10)",
    "Ekadashi (11)", "Dwadashi (12)", "Trayodashi (13)", "Chaturdashi (14)", "Purnima/Amavasya (15)",
    "Pratipada (16)", "Dvitiya (17)", "Tritiya (18)", "Chaturthi (19)", "Panchami (20)",
    "Shashthi (21)", "Saptami (22)", "Ashtami (23)", "Navami (24)", "Dashami (25)",
    "Ekadashi (26)", "Dwadashi (27)", "Trayodashi (28)", "Chaturdashi (29)", "Purnima/Amavasya (30)"
]

def ecliptic_longitude(body, when_utc):
    """Return ecliptic longitude in degrees for a PyEphem body at UTC datetime."""
    body.compute(when_utc)
    ecl = ephem.Ecliptic(body)
    # ecl.lon is an ephem.Angle in radians; convert to degrees
    deg = float(ecl.lon) * (180.0 / math.pi)
    # normalize 0..360
    deg = deg % 360.0
    return deg

def tithi_for_datetime(dt_local, tz_name='UTC', find_end=False, step_minutes=1):
    """
    dt_local: naive or tz-aware datetime in local timezone tz_name
    tz_name: e.g. 'Asia/Kathmandu'
    find_end: if True, search forward to find approximate tithi end time (by step_minutes)
    Returns: dict with tithi_number (1..30), tithi_name, elongation_deg, and optionally end_time_local
    """
    tz = pytz.timezone(tz_name)
    if dt_local.tzinfo is None:
        local_dt = tz.localize(dt_local)
    else:
        local_dt = dt_local.astimezone(tz)

    # convert to UTC string acceptable by PyEphem
    when_utc = local_dt.astimezone(pytz.utc)
    when_ephem = when_utc.strftime("%Y/%m/%d %H:%M:%S")  # PyEphem understands this

    sun = ephem.Sun()
    moon = ephem.Moon()

    sun_lon = ecliptic_longitude(sun, when_ephem)
    moon_lon = ecliptic_longitude(moon, when_ephem)

    elong = (moon_lon - sun_lon) % 360.0  # 0..360
    t_num = int(elong // 12.0) + 1
    t_name = TITHI_NAMES[(t_num - 1) % 30]

    result = {
        "requested_local_datetime": local_dt.strftime("%Y-%m-%d %H:%M:%S %Z%z"),
        "sun_ecl_lon_deg": round(sun_lon, 6),
        "moon_ecl_lon_deg": round(moon_lon, 6),
        "elongation_deg": round(elong, 6),
        "tithi_number": t_num,
        "tithi_name": t_name
    }

    if find_end:
        # step forward until tithi changes; naive linear search
        current_tithi = t_num
        probe_dt = local_dt
        max_search_hours = 48  # safety cap
        max_steps = int((max_search_hours * 60) / step_minutes)
        for i in range(max_steps):
            probe_dt += timedelta(minutes=step_minutes)
            when_utc = probe_dt.astimezone(pytz.utc)
            when_ephem = when_utc.strftime("%Y/%m/%d %H:%M:%S")
            sun_lon = ecliptic_longitude(sun, when_ephem)
            moon_lon = ecliptic_longitude(moon, when_ephem)
            elong = (moon_lon - sun_lon) % 360.0
            t_num_probe = int(elong // 12.0) + 1
            if t_num_probe != current_tithi:
                result["tithi_end_local"] = probe_dt.strftime("%Y-%m-%d %H:%M:%S %Z%z")
                result["tithi_end_utc"] = probe_dt.astimezone(pytz.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
                result["tithi_end_found_by_step_minutes"] = step_minutes
                break
        else:
            result["tithi_end_local"] = None
            result["note"] = f"End not found within {max_search_hours} hours using {step_minutes}-minute steps."

    return result

def find_tithi_in_year(target_tithi, year, tz_name='Asia/Kathmandu'):
    """
    Find all dates in a given year when a specific tithi occurs.
    target_tithi: 1-30 (tithi number to search for)
    year: the year to search in
    Returns: list of (start_date, end_date) tuples for when the tithi occurs
    """
    tz = pytz.timezone(tz_name)
    occurrences = []
    
    # Start from January 1st of the year
    current_date = datetime(year, 1, 1, 0, 0, 0)
    end_date = datetime(year, 12, 31, 23, 59, 59)
    
    in_tithi = False
    tithi_start = None
    
    # Check every 6 hours (tithi lasts ~24 hours on average, so this catches all)
    while current_date <= end_date:
        res = tithi_for_datetime(current_date, tz_name=tz_name, find_end=False)
        current_tithi = res['tithi_number']
        
        if current_tithi == target_tithi and not in_tithi:
            # Entering the tithi - refine to find actual start
            in_tithi = True
            # Go back and find more precise start
            probe = current_date - timedelta(hours=6)
            while True:
                res_probe = tithi_for_datetime(probe, tz_name=tz_name, find_end=False)
                if res_probe['tithi_number'] != target_tithi:
                    break
                probe -= timedelta(hours=1)
            tithi_start = probe + timedelta(hours=1)
            
        elif current_tithi != target_tithi and in_tithi:
            # Exiting the tithi
            in_tithi = False
            tithi_end = current_date
            occurrences.append((tithi_start, tithi_end))
            tithi_start = None
            
        current_date += timedelta(hours=6)
    
    return occurrences

def find_tithi_boundaries(dt, target_tithi, tz_name='Asia/Kathmandu', step_minutes=5):
    """
    Find the start and end time of a tithi that contains the given datetime.
    Returns: (tithi_start, tithi_end) as datetime objects
    """
    # Find tithi start - go backwards
    probe = dt
    max_search_hours = 48
    max_steps = int((max_search_hours * 60) / step_minutes)
    
    for i in range(max_steps):
        probe -= timedelta(minutes=step_minutes)
        res = tithi_for_datetime(probe, tz_name=tz_name, find_end=False)
        if res['tithi_number'] != target_tithi:
            tithi_start = probe + timedelta(minutes=step_minutes)
            break
    else:
        tithi_start = None
    
    # Find tithi end - go forwards
    probe = dt
    for i in range(max_steps):
        probe += timedelta(minutes=step_minutes)
        res = tithi_for_datetime(probe, tz_name=tz_name, find_end=False)
        if res['tithi_number'] != target_tithi:
            tithi_end = probe
            break
    else:
        tithi_end = None
    
    return tithi_start, tithi_end

def format_duration(td):
    """Format a timedelta as hours and minutes string."""
    total_seconds = int(td.total_seconds())
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    return f"{hours}h {minutes}m"

def find_birthday_tithi(birth_datetime, birth_tz='Asia/Kathmandu', search_years=None):
    """
    Given a birth datetime, find what tithi it was, and when that tithi occurs in specified years.
    birth_datetime: datetime object of birth date and time
    search_years: list of years to search, defaults to current year
    """
    if search_years is None:
        search_years = [datetime.now().year]
    
    # Get the tithi at the exact birth time
    birth_tithi_info = tithi_for_datetime(birth_datetime, tz_name=birth_tz, find_end=True, step_minutes=5)
    birth_tithi = birth_tithi_info['tithi_number']
    birth_tithi_name = birth_tithi_info['tithi_name']
    
    # Find the exact boundaries of the birth tithi
    birth_tithi_start, birth_tithi_end = find_tithi_boundaries(
        birth_datetime, birth_tithi, birth_tz, step_minutes=5
    )
    
    # Calculate time elapsed from tithi start to birth
    time_from_tithi_start = birth_datetime - birth_tithi_start
    tithi_total_duration = birth_tithi_end - birth_tithi_start
    
    print("=" * 70)
    print("TITHI BIRTHDAY FINDER")
    print("=" * 70)
    
    print("\nBIRTH DETAILS:")
    print("-" * 70)
    print(f"Birth Date:       {birth_datetime.strftime('%B %d, %Y')}")
    print(f"Birth Time:       {birth_datetime.strftime('%I:%M %p')}")
    print(f"Birth Tithi:      {birth_tithi_name}")
    
    # Determine if it's Shukla Paksha (waxing, 1-15) or Krishna Paksha (waning, 16-30)
    if birth_tithi <= 15:
        paksha = "Shukla Paksha (Waxing Moon / Bright Half)"
    else:
        paksha = "Krishna Paksha (Waning Moon / Dark Half)"
    print(f"Paksha:           {paksha}")
    
    print("\nBIRTH TITHI TIMING:")
    print("-" * 70)
    print(f"Tithi Started:    {birth_tithi_start.strftime('%B %d, %Y at %I:%M %p')}")
    print(f"Tithi Ended:      {birth_tithi_end.strftime('%B %d, %Y at %I:%M %p')}")
    print(f"Tithi Duration:   {format_duration(tithi_total_duration)}")
    print(f"Time from Tithi Start to Birth: {format_duration(time_from_tithi_start)}")
    
    # Calculate percentage into the tithi
    percentage_into_tithi = (time_from_tithi_start.total_seconds() / tithi_total_duration.total_seconds()) * 100
    print(f"Position in Tithi: {percentage_into_tithi:.1f}% into the tithi")
    
    print("\n" + "=" * 70)
    print("TITHI BIRTHDAYS - WHEN TO CELEBRATE")
    print("=" * 70)
    
    for year in search_years:
        print(f"\nYear {year}:")
        print("-" * 70)
        occurrences = find_tithi_in_year(birth_tithi, year, birth_tz)
        
        if occurrences:
            for i, (start, end) in enumerate(occurrences, 1):
                current_tithi_duration = end - start
                
                # Calculate the exact celebration time based on elapsed time from birth
                # Scale the elapsed time proportionally to this tithi's duration
                scale_factor = current_tithi_duration.total_seconds() / tithi_total_duration.total_seconds()
                scaled_elapsed = timedelta(seconds=time_from_tithi_start.total_seconds() * scale_factor)
                exact_celebration_time = start + scaled_elapsed
                
                # Find the main day (when tithi is present at noon)
                check_date = start
                main_days = []
                while check_date <= end:
                    noon = datetime(check_date.year, check_date.month, check_date.day, 12, 0, 0)
                    if start <= noon <= end:
                        main_days.append(noon)
                    check_date += timedelta(days=1)
                
                print(f"\n   Occurrence #{i}:")
                print(f"   Tithi starts:  {start.strftime('%B %d, %Y at %I:%M %p')}")
                print(f"   Tithi ends:    {end.strftime('%B %d, %Y at %I:%M %p')}")
                print(f"   Duration:      {format_duration(current_tithi_duration)}")
                print(f"   ")
                print(f"   EXACT BIRTH MOMENT THIS YEAR:")
                print(f"   --> {exact_celebration_time.strftime('%B %d, %Y at %I:%M %p')} ({exact_celebration_time.strftime('%A')})")
                print(f"       (This is {format_duration(scaled_elapsed)} after tithi started,")
                print(f"        matching {percentage_into_tithi:.1f}% into the tithi like at birth)")
                
                if main_days:
                    print(f"   ")
                    print(f"   Celebration day(s):")
                    for md in main_days:
                        print(f"   --> {md.strftime('%B %d, %Y')} ({md.strftime('%A')})")
        else:
            print("   No occurrences found.")
    
    print("\n" + "=" * 70)
    return birth_tithi, birth_tithi_name

# Example usage:
if __name__ == "__main__":
    import json
    
    # Your friend's birth date: December 27, 2003 at 3:08 PM
    friends_birthday = datetime(2003, 12, 27, 15, 8, 0)
    
    # Find tithi birthday for 2025 and 2026
    find_birthday_tithi(
        birth_datetime=friends_birthday,
        birth_tz='Asia/Kathmandu',
        search_years=[2025, 2026]
    )

