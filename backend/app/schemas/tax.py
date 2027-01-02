from datetime import date
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator


class TaxChange(BaseModel):
    """A rate of 0 stops the tax."""

    starts_on: date
    rate: Annotated[Decimal, Field(ge=0, le=100, decimal_places=2)]
    registration_number: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=30, pattern=r"^[A-Za-z0-9 /.-]*$")
    ] = ""

    @model_validator(mode="after")
    def registered(self) -> Self:
        if self.rate and not self.registration_number:
            raise ValueError("Enter the tax registration number")
        if not self.rate:
            self.registration_number = ""
        return self


class TaxEntry(BaseModel):
    starts_on: date
    rate: float
    registration_number: str

    model_config = {"from_attributes": True}


class TaxSettings(BaseModel):
    now: TaxEntry | None  # None without tax
    entries: list[TaxEntry]  # the newest first, with those that have yet to start
