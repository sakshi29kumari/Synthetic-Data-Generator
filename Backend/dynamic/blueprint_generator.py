"""
Universal Blueprint Generator — Phase 3

Converts an enriched schema (from Column Intelligence Engine) into a generation 
blueprint that future synthetic data generators, validators, relationship detectors,
business rule engines, and AI agents can consume.

Pipeline position:
    Raw File → Parser → Raw Schema → enrich_schema() → generate_blueprint() → Blueprint

This module does NOT implement data generation, relationship detection, business rules, 
or AI/LLM integration. It only produces the blueprint structure.
"""

import os
import json
import uuid
import logging
import re
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any

def get_clean_id_prefix(col_name: str, sheet_name: str = "") -> str:
    # Clean up name: remove underscores, hyphens, and the suffix '_id' or 'id'
    clean = re.sub(r'(_id|id|_code|code)$', '', col_name, flags=re.IGNORECASE).strip()
    clean = re.sub(r'[^a-zA-Z]', '', clean) # Keep only alphabetic letters
    if len(clean) >= 3:
        return clean[:3].upper()
    
    # If too short, try using sheet name
    if sheet_name:
        sheet_clean = re.sub(r'[^a-zA-Z]', '', sheet_name)
        if len(sheet_clean) >= 3:
            return sheet_clean[:3].upper()
            
    # Fallback to original col name
    orig_clean = re.sub(r'[^a-zA-Z]', '', col_name)
    if orig_clean.lower() == "id":
        return "IDX"
    if len(orig_clean) >= 3:
        return orig_clean[:3].upper()
    return (orig_clean + "XXX")[:3].upper()

# Setup local logger
logger = logging.getLogger("blueprint_generator")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)


# ============================================================
# GENERATOR MAPPING
# Maps semantic_type → concrete generator name
# ============================================================

GENERATOR_MAPPING = {
    # Person
    "first_name": "first_name_generator",
    "last_name": "last_name_generator",
    "full_name": "name_generator",

    # Identifiers
    "employee_id": "employee_id_generator",
    "patient_id": "patient_id_generator",
    "customer_id": "customer_id_generator",
    "order_id": "order_id_generator",
    "account_number": "account_number_generator",

    # Dates
    "dob": "date_generator",
    "admission_date": "date_generator",
    "discharge_date": "date_generator",
    "order_date": "date_generator",
    "joining_date": "date_generator",
    "start_date": "date_generator",
    "end_date": "date_generator",

    # Financial
    "salary": "currency_generator",
    "balance": "currency_generator",
    "amount": "currency_generator",
    "premium": "currency_generator",
    "tax": "currency_generator",

    # Contact
    "phone": "phone_generator",
    "email": "email_generator",
    "address": "address_generator",

    # Location
    "city": "city_generator",
    "state": "state_generator",
    "country": "country_generator",
    "zip_code": "zip_code_generator",

    # Healthcare / Banking codes
    "diagnosis_code": "category_generator",
    "cpt_code": "string_generator",
    "ifsc": "string_generator",
    "micr": "string_generator",

    # Boolean
    "active": "boolean_generator",
    "deleted": "boolean_generator",
    "verified": "boolean_generator",

    # Generic fallbacks
    "integer": "integer_generator",
    "float": "float_generator",
    "string": "string_generator",
    "count": "integer_generator",
    "status": "category_generator",
    "pattern": "pattern_generator",
    
    # Category Library Mappings
    "gender": "category_generator",
    "flag": "category_generator",
    "marital_status": "category_generator",
    "blood_group": "category_generator",
    "department": "category_generator",
    "priority": "category_generator",
    "country": "category_generator",
    "state": "category_generator",
    "city": "category_generator",
    "payment_status": "category_generator",
    "order_status": "category_generator",
    "employment_type": "category_generator",
    "customer_type": "category_generator",
    "patient_status": "category_generator",
    "diagnosis_status": "category_generator",
    "diagnosis_code": "category_generator",
    "claim_status": "category_generator",
    "approval_status": "category_generator",
    "risk_level": "category_generator",
    "severity": "category_generator",
    "shift": "category_generator",
    "grade": "category_generator",
    "rating": "category_generator",
    "product_name": "product_name_generator",
    "company_name": "company_name_generator",
    "carrier_name": "carrier_generator",
    "person_name": "person_name_generator",
    "review_text": "review_generator",
    "tracking_number": "tracking_generator",
    "warehouse_code": "warehouse_generator",
    "discount_code": "discount_code_generator",
    "product_sku": "sku_generator",
    "store_name": "company_name_generator",
    "payment_method": "category_generator",

    # --- NEW UPPERCASE SEMANTIC TYPES MATCHING ---
    "PERSON_NAME": "name_generator",
    "EMAIL": "email_generator",
    "PHONE": "phone_generator",
    "ADDRESS": "address_generator",
    "CITY": "city_generator",
    "STATE": "state_generator",
    "COUNTRY": "country_generator",
    "ZIP": "zip_code_generator",
    "COMPANY": "company_name_generator",
    "PRODUCT": "product_name_generator",
    "SKU": "sku_generator",
    "TRACKING": "tracking_generator",
    "ORDER_ID": "order_id_generator",
    "CUSTOMER_ID": "customer_id_generator",
    "SUPPLIER_ID": "supplier_id_generator",
    "PAYMENT": "payment_id_generator",
    "PAYMENT_METHOD": "category_generator",
    "STATUS": "category_generator",
    "CATEGORY": "category_generator",
    "DATE": "date_generator",
    "AMOUNT": "currency_generator",
    "PERCENT": "float_generator",
    "TEXT": "text_generator",
    "COMMENT": "text_generator",
    "REVIEW": "review_generator",
    "RATING": "integer_generator",
    "BOOLEAN": "boolean_generator",
    "GENERIC": "string_generator"
}


# ============================================================
# PATTERN TEMPLATES
# Default ID patterns for identifier semantic types
# ============================================================

PATTERN_TEMPLATES = {
    "employee_id": {"prefix": "EMP", "pattern": "EMP{seq:6}", "regex": r"^EMP\d{6}$"},
    "patient_id": {"prefix": "PAT", "pattern": "PAT{seq:6}", "regex": r"^PAT\d{6}$"},
    "customer_id": {"prefix": "CUS", "pattern": "CUS{seq:6}", "regex": r"^CUS\d{6}$"},
    "order_id": {"prefix": "ORD", "pattern": "ORD{seq:6}", "regex": r"^ORD\d{6}$"},
    "account_number": {"prefix": "ACC", "pattern": "ACC{seq:6}", "regex": r"^ACC\d{6}$"},
    "zip_code": {"prefix": "", "pattern": "{seq:5}", "regex": r"^\d{5}$"},
}


# ============================================================
# UNIQUENESS RULES
# Semantic types that are inherently unique
# ============================================================

UNIQUENESS_RULES = {
    "employee_id", "patient_id", "customer_id", "order_id",
    "account_number", "email",
    "CUSTOMER_ID", "ORDER_ID", "SUPPLIER_ID", "EMAIL"
}


# ============================================================
# NULLABLE RULES
# Semantic types that should NEVER be null
# ============================================================

NON_NULLABLE_TYPES = {
    "employee_id", "patient_id", "customer_id", "order_id",
    "account_number", "first_name", "last_name", "full_name",
    "CUSTOMER_ID", "ORDER_ID", "SUPPLIER_ID", "PERSON_NAME"
}


# ============================================================
# DEFAULT VALUES
# Sensible default values per semantic type
# ============================================================

DEFAULT_VALUES = {
    "active": True,
    "deleted": False,
    "verified": False,
    "status": "active",
    "country": "US",
}


# ============================================================
# DEPENDENCY PLACEHOLDERS
# Pre-defined dependency stubs for future modules
# These are stored in the blueprint but NOT executed
# ============================================================

DEPENDENCY_PLACEHOLDERS = {
    "dob": [{"target": "age", "rule": "CALCULATE_AGE_FROM_DOB"}],
    "start_date": [{"target": "end_date", "rule": "END_DATE_AFTER_START_DATE"}],
    "amount": [{"target": "tax", "rule": "CALCULATE_TAX_FROM_AMOUNT"}],
    "salary": [{"target": "tax", "rule": "CALCULATE_TAX_FROM_SALARY"}],
    "admission_date": [{"target": "discharge_date", "rule": "DISCHARGE_AFTER_ADMISSION"}],
}


# ============================================================
# BLUEPRINT COLUMN DATACLASS
# ============================================================

@dataclass
class BlueprintColumn:
    """Represents a single column's generation blueprint."""
    name: str
    semantic_type: str
    generator: str
    unique: bool = False
    nullable: bool = True
    pattern: Optional[str] = None
    dependencies: List[dict] = field(default_factory=list)
    default_value: Any = None
    constraints: dict = field(default_factory=dict)
    description: str = ""
    confidence: float = 1.0
    source: str = "Generic"

    def to_dict(self) -> dict:
        """Serialize to a plain dictionary for JSON export."""
        return asdict(self)


# ============================================================
# BLUEPRINT GENERATION LOGIC
# ============================================================

def derive_prefix(table_name: str, col_name: str, used_prefixes: set) -> str:
    # Use table_name primarily, fall back to col_name
    name = table_name if table_name and table_name.lower() != "unknown" else col_name
    # Clean up name
    clean = name.replace("_", " ").replace("-", " ")
    clean = re.sub(r'(_id|id|_code|code)$', '', clean, flags=re.IGNORECASE).strip()
    clean = re.sub(r'[^a-zA-Z\s]', '', clean).strip()
    clean = re.sub(r'\s+', ' ', clean)
    words = clean.split()
    
    prefix = ""
    if len(words) >= 3:
        prefix = "".join(w[0] for w in words[:3]).upper()
    elif len(words) == 2:
        w1, w2 = words[0], words[1]
        p_candidates = [
            (w1[0] + w2[0] + (w2[1] if len(w2) > 1 else "")).upper(),
            (w1[0] + w2[0] + (w2[-1] if len(w2) > 1 else "")).upper(),
            (w1[0] + (w1[1] if len(w1) > 1 else "") + w2[0]).upper(),
        ]
        for p in p_candidates:
            if len(p) == 3 and p not in used_prefixes:
                prefix = p
                break
        if not prefix:
            prefix = (w1[0] + w2[0]).upper()
    else:
        word = words[0] if words else "GEN"
        if word.lower() in ("order", "orders"):
            prefix = "ORD"
        elif word.lower() in ("customer", "customers"):
            prefix = "CUST"
        elif len(word) >= 4:
            prefix = word[:4].upper()
        elif len(word) >= 3:
            prefix = word[:3].upper()
        else:
            prefix = word.upper()
            
    # Ensure at least 3 characters
    if len(prefix) < 3:
        source = (clean.replace(" ", "") + "XYZ").upper()
        for char in source:
            if len(prefix) >= 3:
                break
            if char not in prefix:
                prefix += char
                
    base_prefix = prefix
    if base_prefix in used_prefixes:
        # Mutate last character
        for char in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            candidate = base_prefix[:-1] + char
            if candidate not in used_prefixes:
                base_prefix = candidate
                break
        else:
            for num in range(1, 10):
                candidate = base_prefix[:-1] + str(num)
                if candidate not in used_prefixes:
                    base_prefix = candidate
                    break
    
    used_prefixes.add(base_prefix)
    return base_prefix


def generate_column_blueprint(
    column: dict,
    column_lookup: Optional[dict] = None,
    relationships_lookup: Optional[dict] = None,
    current_sheet_name: str = "",
    table_pk_prefixes: Optional[dict] = None
) -> BlueprintColumn:
    """
    Converts a single enriched column dict (from Phase 2 Column Intelligence)
    into a BlueprintColumn with generator, uniqueness, nullable, pattern,
    dependencies, default_value, and constraints.
    """
    name = column.get("name", "unknown")
    semantic_type = column.get("semantic_type", "string")
    datatype = column.get("datatype", "string")
    raw_constraints = column.get("constraints", {})
    
    logger.debug(f"Generating blueprint for column '{name}' (semantic_type={semantic_type})")

    # 1. Resolve generator
    generator_hint = column.get("generator_hint")
    if generator_hint and generator_hint.endswith("_generator"):
        generator = generator_hint
    else:
        generator = GENERATOR_MAPPING.get(semantic_type, "string_generator")

    # 2. Resolve uniqueness
    is_unique = (
        semantic_type in UNIQUENESS_RULES
        or raw_constraints.get("unique", False)
    )

    # 3. Resolve nullable
    is_nullable = (
        semantic_type not in NON_NULLABLE_TYPES
        and raw_constraints.get("nullable", True)
    )

    parent_table = raw_constraints.get("parent_table")
    parent_field = raw_constraints.get("parent_field")

    # 4. Resolve pattern
    # Determine resolved semantic type or name ending
    sem_for_pat = semantic_type
    if not sem_for_pat or sem_for_pat in ["string", "unknown"]:
        if name.lower().endswith("_id"):
            sem_for_pat = name.lower().strip()
    
    prefix = None
    if parent_table and table_pk_prefixes:
        prefix = table_pk_prefixes.get(parent_table.lower())
    elif table_pk_prefixes and current_sheet_name:
        is_pk_col = (name.lower() == "id" or 
                     name.lower() == f"{current_sheet_name.lower()}_id" or 
                     raw_constraints.get("pk") or 
                     raw_constraints.get("primary_key"))
        if is_pk_col:
            prefix = table_pk_prefixes.get(current_sheet_name.lower())

    pattern_info = None
    is_id_col = (
        name.lower() == "id"
        or name.lower().endswith("id")
        or name.lower().endswith("_id")
        or sem_for_pat.endswith("_id")
        or "id_generator" in generator
    )
    
    if is_id_col:
        prefix = get_clean_id_prefix(name, current_sheet_name)
        digit_width = 5
        template = PATTERN_TEMPLATES.get(sem_for_pat)
        if template:
            match = re.search(r'\{seq:(\d+)\}', template.get("pattern", ""))
            if match:
                digit_width = int(match.group(1))
        pattern_info = {"prefix": prefix, "pattern": f"{prefix}{{seq:{digit_width}}}", "regex": rf"^{prefix}\d{{{digit_width}}}$"}
    elif prefix:
        pattern_info = {"prefix": prefix, "pattern": f"{prefix}{{seq:3}}", "regex": rf"^{prefix}\d{{3}}$"}
    else:
        pattern_info = PATTERN_TEMPLATES.get(sem_for_pat)
        if not pattern_info and sem_for_pat.endswith("_id"):
            prefix_part = sem_for_pat[:-3].upper()
            if len(prefix_part) >= 4:
                prefix = prefix_part[:4]
            elif len(prefix_part) >= 3:
                prefix = prefix_part[:3]
            else:
                prefix = prefix_part
            pattern_info = {"prefix": prefix, "pattern": f"{prefix}{{seq:3}}", "regex": rf"^{prefix}\d{{3}}$"}

    pattern = pattern_info["pattern"] if pattern_info else None
    if "pattern_value" in raw_constraints:
        pattern = raw_constraints["pattern_value"]

    # 5. Resolve dependencies
    dependencies = []
    formula_expr = raw_constraints.get("formula")
    desc = column.get("description", "") or ""
    desc_lower = desc.lower()
    
    sheet_cols = []
    if column_lookup and current_sheet_name:
        sheet_cols = [col_dict for (s_name, c_name), col_dict in column_lookup.items() if s_name == current_sheet_name.lower()]
        
    for other_col in sheet_cols:
        other_name = other_col.get("name")
        if other_name.lower() == name.lower():
            continue
            
        esc_name = re.escape(other_name.lower())
        esc_name_no_under = re.escape(other_name.lower().replace("_", ""))
        
        in_formula = formula_expr and (re.search(r'\b' + esc_name + r'\b', formula_expr.lower()) or 
                                       re.search(r'\b' + esc_name_no_under + r'\b', formula_expr.lower()))
        in_desc = desc and (re.search(r'\b' + esc_name + r'\b', desc_lower) or 
                            re.search(r'\b' + esc_name_no_under + r'\b', desc_lower))
        
        if in_formula or in_desc:
            rule = "MULTIPLY"
            if "discount" in other_name.lower():
                rule = "APPLY_PERCENT_DISCOUNT"
            elif "/" in (formula_expr or ""):
                rule = "DIVIDE"
            elif "+" in (formula_expr or ""):
                rule = "ADD"
            elif "-" in (formula_expr or ""):
                rule = "SUBTRACT"
                
            dependencies.append({
                "target": other_name,
                "rule": rule
            })

    if not dependencies:
        dependencies = DEPENDENCY_PLACEHOLDERS.get(semantic_type, [])

    # 6. Resolve default value
    default_value = DEFAULT_VALUES.get(semantic_type, None)

    # 7. Build consolidated constraints block
    resolved_min = raw_constraints.get("range_min", raw_constraints.get("min", None))
    resolved_max = raw_constraints.get("range_max", raw_constraints.get("max", None))
    
    constraints = {
        "min": resolved_min,
        "max": resolved_max,
        "length": raw_constraints.get("max_length", None),
        "unique": is_unique,
        "nullable": is_nullable,
        "allowed_values": raw_constraints.get("categories", None),
        "regex": pattern_info["regex"] if pattern_info else None,
    }

    # Add date range constraints if present
    if raw_constraints.get("start_date"):
        constraints["start_date"] = raw_constraints["start_date"]
    if raw_constraints.get("end_date"):
        constraints["end_date"] = raw_constraints["end_date"]
    if raw_constraints.get("date_format"):
        constraints["date_format"] = raw_constraints["date_format"]

    # Add min_length if present
    if raw_constraints.get("min_length") is not None:
        constraints["min_length"] = raw_constraints["min_length"]
        
    # Copy pattern values if present
    if "pattern_value" in raw_constraints:
        constraints["pattern_value"] = raw_constraints["pattern_value"]
        if "seq_start" in raw_constraints:
            constraints["seq_start"] = raw_constraints["seq_start"]

    # Copy parent relationship/foreign key details
    if parent_table:
        constraints["parent_table"] = parent_table
    if parent_field:
        constraints["parent_field"] = parent_field
    if "is_master_lookup" in raw_constraints:
        constraints["is_master_lookup"] = raw_constraints["is_master_lookup"]
    if "master_table" in raw_constraints:
        constraints["master_table"] = raw_constraints["master_table"]

    # Pass through enriched description-parsed fields
    if "category_mapping" in raw_constraints:
        constraints["category_mapping"] = raw_constraints["category_mapping"]
    if "date_after_column" in raw_constraints:
        constraints["date_after_column"] = raw_constraints["date_after_column"]
    if "formula" in raw_constraints:
        constraints["formula"] = raw_constraints["formula"]
    if "categories" in raw_constraints:
        constraints["categories"] = raw_constraints["categories"]

    # Priority 0: Foreign Key Uniqueness and Pattern Inheritance
    if parent_table and parent_field:
        semantic_type = "foreign_key"
        # Force unique = False for FK unless explicitly specified in constraints OR relationships_lookup is One-One
        is_unique = False
        if relationships_lookup and current_sheet_name:
            card = relationships_lookup.get((current_sheet_name.lower(), name.lower()))
            if card in ["One-One", "1:1"]:
                is_unique = raw_constraints.get("unique", True)
        constraints["unique"] = is_unique
        
        if column_lookup:
            parent_col = column_lookup.get((parent_table.lower(), parent_field.lower()))
            if parent_col:
                # Resolve parent generator
                parent_gen_hint = parent_col.get("generator_hint")
                if parent_gen_hint and parent_gen_hint.endswith("_generator"):
                    generator = parent_gen_hint
                else:
                    parent_sem = parent_col.get("semantic_type", "string")
                    generator = GENERATOR_MAPPING.get(parent_sem, "string_generator")
                
                # Resolve parent pattern
                parent_constraints = parent_col.get("constraints", {})
                parent_pattern_info = None
                p_prefix = table_pk_prefixes.get(parent_table.lower()) if table_pk_prefixes else None
                if p_prefix:
                    parent_pattern_info = {"prefix": p_prefix, "pattern": f"{p_prefix}{{seq:3}}", "regex": rf"^{p_prefix}\d{{3}}$"}
                else:
                    parent_pattern_info = PATTERN_TEMPLATES.get(parent_col.get("semantic_type"))
                    if not parent_pattern_info and parent_col.get("semantic_type", "").endswith("_id"):
                        p_sem = parent_col.get("semantic_type")
                        p_prefix = p_sem[:-3].upper()
                        parent_pattern_info = {"prefix": p_prefix, "pattern": f"{p_prefix}{{seq:3}}", "regex": rf"^{p_prefix}\d{{3}}$"}
                
                if "pattern_value" in parent_constraints:
                    pattern = parent_constraints["pattern_value"]
                    constraints["pattern_value"] = pattern
                    if "seq_start" in parent_constraints:
                        constraints["seq_start"] = parent_constraints["seq_start"]
                elif parent_pattern_info:
                    pattern = parent_pattern_info["pattern"]
                    constraints["regex"] = parent_pattern_info["regex"]

    # Priority 4: Dynamic ID Generator mapping fallback
    if semantic_type.endswith("_id") or name.lower().endswith("_id"):
        # Determine the entity type from semantic_type or name
        entity_type = semantic_type if semantic_type.endswith("_id") else f"{name.lower().strip()}"
        if not entity_type.endswith("_id"):
            entity_type = f"{entity_type}_id"
        
        # If the generator is one of the fallback string/generic generators, map it to the specific entity id generator
        if generator in ["string_generator", "customer_id_generator", "generic_identifier_generator", "generic_identifier"]:
            generator = f"{entity_type}_generator"
        elif generator == "string_generator" and not generator_hint:
            generator = f"{entity_type}_generator"

    is_date_type = (datatype == "date" or "date" in semantic_type.lower() or "date" in name.lower() or generator == "date_generator")
    if is_date_type:
        generator = "date_generator"
        semantic_type = "DATE"
        constraints["allowed_values"] = None
        constraints["categories"] = None
        if "categories" in constraints:
            del constraints["categories"]
        if "allowed_values" in constraints:
            del constraints["allowed_values"]
        # Date columns should never receive numeric-only constraints
        for k in ["min", "max", "range_min", "range_max", "min_value", "max_value"]:
            if k in constraints:
                del constraints[k]
    else:
        # Non-date columns should never receive date-only constraints
        for k in ["date_after_column", "start_date", "end_date", "date_format"]:
            if k in constraints:
                del constraints[k]

    return BlueprintColumn(
        name=name,
        semantic_type=semantic_type,
        generator=generator,
        unique=is_unique,
        nullable=is_nullable,
        pattern=pattern,
        dependencies=dependencies,
        default_value=default_value,
        constraints=constraints,
        description=column.get("description", ""),
        confidence=column.get("confidence", 1.0),
        source=column.get("source", "Generic"),
    )


def generate_blueprint(enriched_schema: dict) -> dict:
    """
    Converts a full enriched schema (multi-sheet) into a generation blueprint.
    """
    if not enriched_schema or "sheets" not in enriched_schema:
        logger.error("Invalid or empty enriched schema provided to blueprint generator.")
        raise ValueError("Cannot generate blueprint from an empty or invalid schema.")

    filename = enriched_schema.get("filename", "unknown")
    logger.info(f"Generating blueprint for enriched schema '{filename}'...")

    blueprint_sheets = []

    # Build lookup map of (sheet_name.lower(), column_name.lower()) -> column_dict
    column_lookup = {}
    for sheet in enriched_schema.get("sheets", []):
        sheet_name_lower = sheet.get("sheet_name", "").lower()
        for col in sheet.get("columns", []):
            col_name_lower = col.get("name", "").lower()
            column_lookup[(sheet_name_lower, col_name_lower)] = col

    # Build relationships lookup map: (child_table.lower(), child_field.lower()) -> cardinality
    relationships = enriched_schema.get("relationships", [])
    relationships_lookup = {}
    for rel in relationships:
        child_table = rel.get("child_table", "").lower()
        child_field = rel.get("child_field", "").lower()
        relationships_lookup[(child_table, child_field)] = rel.get("cardinality", "One-Many")

    # Pre-compute table PK prefixes
    table_pk_prefixes = {}
    used_prefixes = set(["EMP", "PAT", "CUS", "ORD", "ACC", "GEN"])
    for sheet in enriched_schema.get("sheets", []):
        sheet_name = sheet.get("sheet_name", "unknown")
        pk_col_name = None
        for col in sheet.get("columns", []):
            is_pk = (col.get("constraints", {}).get("pk") or 
                     col.get("constraints", {}).get("primary_key") or 
                     col.get("name", "").lower() == f"{sheet_name.lower()}_id" or 
                     col.get("name", "").lower() == "id")
            if is_pk:
                pk_col_name = col.get("name")
                break
        if not pk_col_name and sheet.get("columns", []):
            pk_col_name = sheet["columns"][0].get("name")
        derived = derive_prefix(sheet_name, pk_col_name, used_prefixes)
        table_pk_prefixes[sheet_name.lower()] = derived

    for sheet in enriched_schema.get("sheets", []):
        sheet_name = sheet.get("sheet_name", "unknown")
        is_empty = sheet.get("is_empty", False)

        if is_empty:
            logger.info(f"Skipping empty sheet '{sheet_name}'.")
            blueprint_sheets.append({
                "sheet_name": sheet_name,
                "is_empty": True,
                "columns": [],
            })
            continue

        blueprint_columns = []
        for col in sheet.get("columns", []):
            try:
                bp_col = generate_column_blueprint(col, column_lookup, relationships_lookup, sheet_name, table_pk_prefixes)
                blueprint_columns.append(bp_col.to_dict())
            except Exception as e:
                logger.error(f"Failed to generate blueprint for column '{col.get('name')}' in sheet '{sheet_name}': {e}")
                # Fallback: create a minimal string generator blueprint
                blueprint_columns.append(BlueprintColumn(
                    name=col.get("name", "unknown"),
                    semantic_type="string",
                    generator="string_generator",
                    constraints={"min": None, "max": None, "length": None,
                                 "unique": False, "nullable": True,
                                 "allowed_values": None, "regex": None}
                ).to_dict())

        blueprint_sheets.append({
            "sheet_name": sheet_name,
            "is_empty": False,
            "columns": blueprint_columns,
        })

    blueprint = {
        "source_schema_id": enriched_schema.get("schema_id", None),
        "filename": filename,
        "file_type": enriched_schema.get("file_type", "unknown"),
        "sheets": blueprint_sheets,
    }

    if "master_data" in enriched_schema:
        blueprint["master_data"] = enriched_schema["master_data"]

    logger.info(f"Blueprint generated successfully for '{filename}' with {len(blueprint_sheets)} sheet(s).")
    return blueprint


# ============================================================
# BLUEPRINT MANAGER — Persistence Layer
# ============================================================

class BlueprintManager:
    """
    Manages storage, retrieval, listing, and deletion of generation blueprints.
    Follows the same pattern as SchemaManager in schema_reader.py.
    """

    def __init__(self, storage_dir: Optional[str] = None):
        if storage_dir is None:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            self.storage_dir = os.path.join(current_dir, "blueprints")
        else:
            self.storage_dir = storage_dir

        os.makedirs(self.storage_dir, exist_ok=True)
        self._cache: Dict[str, dict] = {}
        self._load_all_from_disk()

    def _load_all_from_disk(self):
        """Loads all blueprint JSON files from disk into the in-memory cache."""
        try:
            for filename in os.listdir(self.storage_dir):
                if filename.endswith(".json"):
                    blueprint_id = filename.rsplit(".", 1)[0]
                    file_path = os.path.join(self.storage_dir, filename)
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            self._cache[blueprint_id] = json.load(f)
                    except Exception as e:
                        logger.warning(f"Failed to load blueprint {filename} from disk: {e}")
        except Exception as e:
            logger.error(f"Error accessing blueprint storage directory: {e}")

    def save_blueprint(self, blueprint: dict, blueprint_id: Optional[str] = None) -> str:
        """Persists a blueprint to disk and cache. Returns the blueprint_id."""
        if blueprint_id is None:
            blueprint_id = str(uuid.uuid4())

        blueprint["blueprint_id"] = blueprint_id
        self._cache[blueprint_id] = blueprint

        file_path = os.path.join(self.storage_dir, f"{blueprint_id}.json")
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(blueprint, f, indent=4, ensure_ascii=False, default=str)
            logger.info(f"Successfully saved blueprint ID {blueprint_id} to disk.")
        except Exception as e:
            logger.error(f"Failed to save blueprint {blueprint_id} to disk: {e}")
            raise RuntimeError(f"Failed to persist blueprint on disk: {str(e)}")

        return blueprint_id

    def get_blueprint(self, blueprint_id: str) -> Optional[dict]:
        """Retrieves a blueprint by its ID from cache."""
        return self._cache.get(blueprint_id)

    def list_blueprints(self) -> List[dict]:
        """Returns summary metadata for all stored blueprints."""
        return [
            {
                "blueprint_id": bid,
                "source_schema_id": bp.get("source_schema_id", None),
                "filename": bp.get("filename", "unknown"),
                "file_type": bp.get("file_type", "unknown"),
                "sheet_count": len(bp.get("sheets", [])),
            }
            for bid, bp in self._cache.items()
        ]

    def delete_blueprint(self, blueprint_id: str) -> bool:
        """Deletes a blueprint from cache and disk."""
        if blueprint_id in self._cache:
            del self._cache[blueprint_id]
            file_path = os.path.join(self.storage_dir, f"{blueprint_id}.json")
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    logger.info(f"Deleted blueprint file {file_path}")
                except Exception as e:
                    logger.error(f"Failed to delete blueprint file {file_path}: {e}")
            return True
        return False

    def reload_blueprint(self, blueprint_id: str) -> Optional[dict]:
        """Reloads a specific blueprint from disk into cache and returns it."""
        file_path = os.path.join(self.storage_dir, f"{blueprint_id}.json")
        if not os.path.exists(file_path):
            logger.warning(f"Blueprint file not found for reload: {file_path}")
            return None
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                blueprint = json.load(f)
            self._cache[blueprint_id] = blueprint
            logger.info(f"Reloaded blueprint {blueprint_id} from disk.")
            return blueprint
        except Exception as e:
            logger.error(f"Failed to reload blueprint {blueprint_id}: {e}")
            return None
