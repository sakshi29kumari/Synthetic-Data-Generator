from simpleeval import simple_eval

def apply_custom_formulas(row: dict, formulas: list) -> dict:
    """
    Evaluates each formula against the row's existing fields and
    writes/overwrites target_field in the row. Formulas are applied
    in the order given, so later formulas can reference fields produced
    by earlier formulas (e.g. qc_status can reference deviation_flag).
    Wrap each eval in try/except — on error, leave the field unset and
    log a warning (do not crash the whole generation run).
    """
    for f in formulas:
        try:
            expression = f.get("expression") if isinstance(f, dict) else getattr(f, "expression", None)
            target_field = f.get("target_field") if isinstance(f, dict) else getattr(f, "target_field", None)
            field_type = f.get("field_type", "float") if isinstance(f, dict) else getattr(f, "field_type", "float")

            if not expression or not target_field:
                continue

            result = simple_eval(expression, names=row)

            # Cast result based on field_type
            if field_type == "bool":
                result = bool(result)
            elif field_type == "int":
                result = int(result)
            elif field_type == "float":
                result = float(result)
            elif field_type == "str":
                result = str(result)

            row[target_field] = result
        except Exception as e:
            # log/print warning, skip this field for this row
            print(f"Warning: Failed to evaluate formula '{expression}' for field '{target_field}': {e}")
            pass
    return row
