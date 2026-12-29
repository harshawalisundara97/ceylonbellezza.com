from pydantic import BaseModel


class ArchiveRequest(BaseModel):
    archived: bool
