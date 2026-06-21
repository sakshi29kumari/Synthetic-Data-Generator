import re

def normalize_datatype(raw_type: str) -> str:
    """
    Normalizes raw datatype string into standard set of:
    'integer', 'float', 'string', 'date', 'boolean', 'category', 'calculated'.
    """
    if not raw_type:
        return "string"
    
    t = str(raw_type).strip().lower()
    
    # 1. Integer check
    if any(k in t for k in ["int", "num", "long", "number", "serial", "bigint", "smallint", "tinyint"]):
        return "integer"
    
    # 2. Float check
    if any(k in t for k in ["float", "double", "decimal", "numeric", "real", "precision"]):
        return "float"
    
    # 3. Date check
    if any(k in t for k in ["date", "time", "timestamp", "datetime"]):
        return "date"
    
    # 4. Boolean check
    if any(k in t for k in ["bool", "bit", "boolean"]):
        return "boolean"
    
    # 5. Category/Enum check
    if any(k in t for k in ["cat", "enum", "choice", "option"]):
        return "category"
    
    # 6. Calculated check
    if any(k in t for k in ["calc", "formula", "expr"]):
        return "calculated"
    
    # Default fallback to string
    return "string"
