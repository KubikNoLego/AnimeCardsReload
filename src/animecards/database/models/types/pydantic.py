from typing import Any

from pydantic import BaseModel
from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import TypeDecorator


class PydanticType(TypeDecorator):
    impl = JSON
    cache_ok = True

    def __init__(
        self,
        model_type: type[BaseModel],
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.model_type = model_type

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(JSONB())

        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value, dialect):
        if value is None:
            return None

        return value.model_dump(mode="json")

    def process_result_value(self, value, dialect):
        if value is None:
            return None

        return self.model_type.model_validate(value)
