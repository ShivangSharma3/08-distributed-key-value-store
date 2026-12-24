import json
from typing import Annotated

from pydantic import BaseModel, Field, JsonValue, field_validator

Key = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,95}$")]


class Write(BaseModel):
    value: JsonValue

    @field_validator("value")
    @classmethod
    def check_size(cls, value):
        if len(json.dumps(value, allow_nan=False)) > 65536:
            raise ValueError("Value exceeds 64 KiB")
        return value


class Record(Write):
    version: int = Field(gt=0)
    deleted: bool = False
