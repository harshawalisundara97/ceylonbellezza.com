from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.fields import Phone, line, text


class ClientRow(BaseModel):
    name: line(150)
    phone: Phone
    email: EmailStr | Literal[""] = ""
    notes: text(5000) = ""


class ImportRequest(BaseModel):
    text: str = Field(max_length=3_000_000)
    save: bool = False  # without it the file is only checked


class ImportProblem(BaseModel):
    row: int
    column: str
    message: str

    model_config = {"from_attributes": True}


class ImportResult(BaseModel):
    new: int
    known: int  # there already, or repeated in the file. These are left as they are
    problems: list[ImportProblem]  # the first ones
    problem_count: int
    ignored_columns: list[str]
    saved: bool
