
from pydantic import BaseModel, ConfigDict


class VerseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
