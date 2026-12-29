"""Tables as files for a spreadsheet."""

import csv
import io
import json
from datetime import datetime

from app import localtime


def _cell(value):
    if isinstance(value, datetime):
        return f"{value.astimezone(localtime.SALON_TZ):%Y-%m-%d %H:%M}"
    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False)
    # People type these, and a spreadsheet would run one that starts like a formula.
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def csv_file(header: list[str], rows) -> str:
    file = io.StringIO()
    file.write("\ufeff")  # lets Excel read Sinhala and Tamil
    writer = csv.writer(file)
    writer.writerow(header)
    writer.writerows([_cell(value) for value in row] for row in rows)
    return file.getvalue()
