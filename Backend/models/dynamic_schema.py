from pydantic import BaseModel
from typing import List, Optional

class FieldSchema(BaseModel):
    name: str
    type: str

    depends_on: Optional[str] = None

    min: Optional[float] = None
    max: Optional[float] = None

    formula: Optional[str] = None

    values: Optional[List[str]] = None

    prefix: Optional[str] = None

    length: Optional[int] = None

    start_date: Optional[str] = None
    end_date: Optional[str] = None

    unique: Optional[bool] = False

    nullable: Optional[bool] = False

    null_probability: Optional[float] = 0.0

    weights: Optional[List[int]] = None


class CustomFormula(BaseModel):
    target_field: str
    expression: str
    field_type: str = "float" # bool, float, int, str


class DynamicRequest(BaseModel):
    num_records: int
    fields: List[FieldSchema]
    custom_formulas: Optional[List[CustomFormula]] = None