import re
from dynamic.schema_reader import (
    normalize_column_name, BaseParser, ExcelParser, CSVParser, JSONParser, PDFParser,
    ParserFactory, SchemaManager, SchemaParserError,
    UnsupportedFormatError, InvalidFileError
)
from dynamic.datatype_normalizer import normalize_datatype

def normalize_expression(expr: str, name_map: dict) -> str:
    if not expr:
        return ""
    # Sort keys by length descending to replace longer names first
    for orig_name in sorted(name_map.keys(), key=len, reverse=True):
        norm_name = name_map[orig_name]
        escaped = re.escape(orig_name)
        pattern = r'(?<![a-zA-Z0-9_])' + escaped + r'(?![a-zA-Z0-9_])'
        expr = re.sub(pattern, norm_name, expr)
    return expr

def parse_schema(request):
    parsed_fields = []
    name_map = {}

    # Extract name mapping first
    for field in request.fields:
        orig_name = field.name
        norm_name = normalize_column_name(orig_name)
        name_map[orig_name] = norm_name

    # Normalize fields
    for field in request.fields:
        field_dict = field.model_dump(exclude_none=True)
        field_dict["name"] = name_map[field.name]
        field_dict["type"] = normalize_datatype(field_dict.get("type", "string"))
        
        # Normalize depends_on if present
        if field_dict.get("depends_on"):
            field_dict["depends_on"] = normalize_column_name(field_dict["depends_on"])
            
        # Normalize formula expression if present
        if field_dict.get("formula"):
            field_dict["formula"] = normalize_expression(field_dict["formula"], name_map)
            
        parsed_fields.append(field_dict)

    parsed_formulas = []
    if request.custom_formulas:
        for formula in request.custom_formulas:
            formula_dict = formula.model_dump(exclude_none=True)
            formula_dict["target_field"] = normalize_column_name(formula_dict.get("target_field", ""))
            formula_dict["field_type"] = normalize_datatype(formula_dict.get("field_type", "float"))
            if formula_dict.get("expression"):
                formula_dict["expression"] = normalize_expression(formula_dict["expression"], name_map)
            parsed_formulas.append(formula_dict)

    return {
        "num_records": request.num_records,
        "fields": parsed_fields,
        "custom_formulas": parsed_formulas
    }