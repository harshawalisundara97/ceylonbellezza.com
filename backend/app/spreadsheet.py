"""Reads the clients or services a salon kept in a spreadsheet."""

import csv
import io
import re
from dataclasses import dataclass, field

from pydantic import BaseModel, ValidationError

from app.client_records import phone_key

MOST_ROWS = 5000


class Unreadable(Exception):
    """The file as a whole can't be used. The text is for the person who chose it."""


@dataclass
class Column:
    label: str
    names: set[str]  # what people call it, in small letters without spaces and signs
    required: bool = False


CLIENT_COLUMNS = {
    "name": Column("Name", {"name", "fullname", "client", "clientname", "customer", "customername"}, True),
    "phone": Column("Phone", {"phone", "phonenumber", "phoneno", "mobile", "mobilenumber", "mobileno", "telephone", "tel", "contact", "contactnumber", "contactno"}, True),
    "email": Column("Email", {"email", "emailaddress", "mail"}),
    "notes": Column("Notes", {"notes", "note", "comments", "remarks"}),
}
SERVICE_COLUMNS = {
    "name": Column("Name", {"name", "service", "servicename", "treatment"}, True),
    "category": Column("Category", {"category", "type", "group"}, True),
    "price": Column("Price", {"price", "pricers", "pricelkr", "cost", "amount", "rate"}, True),
    "duration_minutes": Column("Minutes", {"minutes", "mins", "min", "duration", "durationminutes", "durationmin", "length", "time"}, True),
    "description": Column("Description", {"description", "details"}),
}


@dataclass
class Problem:
    row: int  # as numbered in the spreadsheet
    column: str
    message: str


@dataclass
class Sheet:
    rows: list[tuple[int, BaseModel]] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)
    ignored_columns: list[str] = field(default_factory=list)


def _lines(text: str) -> list[list[str]]:
    text = text.removeprefix("\ufeff")
    if not text.strip():
        raise Unreadable("This file is empty.")
    header = text.lstrip().split("\n", 1)[0]
    separator = max(",;\t", key=header.count)
    lines = []
    try:
        for line in csv.reader(io.StringIO(text, newline=""), delimiter=separator):
            lines.append(line)
            if len(lines) > MOST_ROWS + 1:
                raise Unreadable(f"This file has more than {MOST_ROWS:,} rows. Split it into smaller files.")
    except csv.Error:
        raise Unreadable("This file can't be read. Save it from your spreadsheet as CSV and try again.")
    return lines


def _tidy(column: str, value: str) -> str:
    """Undoes what spreadsheets and people do to phone numbers, prices and lengths."""
    value = value.strip()
    if re.match(r"'[=+@-]", value):  # how this app's own files keep a spreadsheet from running a cell
        value = value[1:]
    if column == "phone" and re.fullmatch(r"[1-9]\d{8}", value):
        return "0" + value  # the spreadsheet took it for a number
    if column == "price":
        return re.sub(r"(?i)^(rs\.?|lkr)|(/=|/-)$|[,\s]", "", value)
    if column == "duration_minutes":
        return re.sub(r"(?i)\s*(minutes|minute|mins|min)\.?$", "", value)
    return value


def _explain(error: dict) -> str:
    kind, limits = error["type"], error.get("ctx", {})
    if error["loc"][0] == "email":
        return "Enter a valid email address, such as name@example.com."
    if kind in ("missing", "string_too_short"):
        return "This is missing."
    if kind == "string_too_long":
        return f"This is too long. Use at most {limits['max_length']} characters."
    if kind == "greater_than_equal":
        return f"This must be at least {limits['ge']:g}."
    if kind == "less_than_equal":
        return f"This must be at most {limits['le']:,g}."
    if kind in ("float_parsing", "int_parsing", "int_from_float", "finite_number"):
        return "This must be a number, such as 1500." if kind.startswith("f") else "This must be a whole number of minutes, such as 45."
    return error["msg"].removeprefix("Value error, ").rstrip(".") + "."


def read(text: str, columns: dict[str, Column], model: type[BaseModel]) -> Sheet:
    lines = _lines(text)
    start = next(n for n, line in enumerate(lines) if any(cell.strip() for cell in line))
    sheet, places = Sheet(), {}
    for place, heading in enumerate(lines[start]):
        plain = re.sub(r"[\W_]", "", heading.casefold())
        column = next((key for key, c in columns.items() if plain in c.names and key not in places), None)
        if column:
            places[column] = place
        elif heading.strip():
            sheet.ignored_columns.append(heading.strip()[:50])
    missing = [c.label for key, c in columns.items() if c.required and key not in places]
    if missing:
        raise Unreadable(f"The first row must name the columns. Not found: {', '.join(missing)}.")

    for number, line in enumerate(lines[start + 1:], start + 2):
        cells = {key: _tidy(key, line[place]) if place < len(line) else "" for key, place in places.items()}
        if not any(cells.values()):
            continue
        # An empty number is missing, not a wrong number.
        cells = {key: value for key, value in cells.items() if value}
        try:
            sheet.rows.append((number, model(**cells)))
        except ValidationError as exc:
            wrong = {error["loc"][0]: error for error in reversed(exc.errors())}  # one message for each cell
            sheet.problems += [Problem(number, columns[key].label, _explain(wrong[key])) for key in columns if key in wrong]
    if not sheet.rows and not sheet.problems:
        raise Unreadable("This file has no rows below the column names.")
    return sheet


def client_key(client: BaseModel) -> str:
    """The same as for bookings: see app/client_records.py."""
    return client.email.lower() or phone_key(client.phone)
