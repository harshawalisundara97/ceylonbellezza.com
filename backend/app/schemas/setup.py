import uuid
from typing import Literal

from pydantic import BaseModel

StepName = Literal["profile", "services", "hours", "team"]


class SetupStep(BaseModel):
    name: StepName
    done: bool
    optional: bool
    services: list[str]

    model_config = {"from_attributes": True}


class SetupRead(BaseModel):
    online_booking: bool
    ready: bool
    steps: list[SetupStep]

    model_config = {"from_attributes": True}


class StuckSalon(BaseModel):
    salon_id: uuid.UUID
    missing: list[StepName]
