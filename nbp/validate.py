from collections import Counter
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator


class Rate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: Annotated[str, Field(min_length=1)]
    code: Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
    mid: Annotated[float, Field(gt=0, allow_inf_nan=False)]


class RateTable(BaseModel):
    model_config = ConfigDict(extra="forbid")

    table: Literal["A"]
    no: Annotated[str, Field(pattern=r"^\d{3}/A/NBP/\d{4}$")]
    effectiveDate: date
    rates: Annotated[list[Rate], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_currencies(self):
        repeated = [code for code, n in Counter(r.code for r in self.rates).items() if n > 1]
        if repeated:
            raise ValueError(f"powtórzone waluty: {', '.join(repeated)}")
        return self


def validate_tables(tables: list[dict]) -> None:
    parsed = TypeAdapter(list[RateTable]).validate_python(tables)
    repeated = [d for d, n in Counter(t.effectiveDate for t in parsed).items() if n > 1]
    if repeated:
        raise ValueError(f"więcej niż jedna tabela na dzień: {', '.join(map(str, repeated))}")
