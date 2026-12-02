"""Date and time conversion helpers."""

import datetime


def replace_placeholders(value, replacements):
    for placeholder, replacement in replacements.items():
        value = value.replace(placeholder, str(replacement))
    return value


def local_timezone():
    return datetime.datetime.now(datetime.timezone.utc).astimezone().tzinfo


def parse_date_header(value):
    result = datetime.datetime.strptime(
        value[0:24], "%a, %d %b %Y %H:%M:%S"
    )
    if value[26] == "+":
        result -= datetime.timedelta(
            hours=int(value[27:29]), minutes=int(value[29:])
        )
    elif value[26] == "-":
        result += datetime.timedelta(
            hours=int(value[27:29]), minutes=int(value[29:])
        )
    return result
