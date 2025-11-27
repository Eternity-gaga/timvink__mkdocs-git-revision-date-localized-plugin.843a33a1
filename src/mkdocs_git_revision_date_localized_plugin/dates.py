from babel.dates import format_date, get_timezone

from datetime import datetime, timezone
from typing import Any, Dict


def get_date_formats(unix_timestamp: float, locale: str='en', time_zone:
    str='UTC', custom_format: str='%d. %B %Y') ->Dict[str, Any]:
    """
    Calculate different date formats / types.

    Args:
        unix_timestamp (float): A timestamp in seconds since 1970. Assumes UTC.
        locale (str): Locale code of language to use. Defaults to 'en'.
        time_zone (str): Timezone database name (https://en.wikipedia.org/wiki/List_of_tz_database_time_zones).
        custom_format (str): strftime format specifier for the 'custom' type

    Returns:
        dict: Different date formats.
    """
    # Convert unix timestamp to datetime in UTC
    dt = datetime.fromtimestamp(unix_timestamp, timezone.utc)
    
    # Get the specified timezone
    tz = get_timezone(time_zone)
    
    # Localize the datetime to the specified timezone
    localized_dt = dt.astimezone(tz)
    
    # Prepare the result dictionary
    result = {
        'unix': unix_timestamp,
        'utc': dt.isoformat(),
        'localized': localized_dt.isoformat(),
        'date': format_date(localized_dt, locale=locale),
        'time': localized_dt.strftime('%H:%M:%S'),
        'datetime': format_date(localized_dt, locale=locale) + ' ' + localized_dt.strftime('%H:%M:%S'),
        'custom': localized_dt.strftime(custom_format),
        'year': localized_dt.year,
        'month': localized_dt.month,
        'day': localized_dt.day,
        'hour': localized_dt.hour,
        'minute': localized_dt.minute,
        'second': localized_dt.second
    }
    
    return result
