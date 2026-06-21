"""
Universal Constraint Engine — Phase 9

Defines generic constraints (Range, Length, Regex, Unique, Nullable, Enum, Numeric, Date, Boolean, String),
checks generated synthetic data for violations, and attempts in-place resolution without record regeneration.
"""

import os
import json
import uuid
import re
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any

logger = logging.getLogger("constraint_engine")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

# ============================================================
# CONSTRAINT DEFINITIONS & REGISTRY
# ============================================================

class Constraint:
    def __init__(self, column: str, constraint_type: str, parameters: dict, severity: str = "hard"):
        self.column = column
        self.constraint_type = constraint_type
        self.parameters = parameters
        self.severity = severity.lower()  # "hard" or "soft"

    def to_dict(self) -> dict:
        return {
            "column": self.column,
            "constraint_type": self.constraint_type,
            "parameters": self.parameters,
            "severity": self.severity
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'Constraint':
        return cls(
            column=data["column"],
            constraint_type=data["constraint_type"],
            parameters=data.get("parameters", {}),
            severity=data.get("severity", "hard")
        )


def validate_and_resolve_range(val: Any, params: dict, severity: str) -> tuple[bool, Any, str]:
    """Clamps numeric value within min/max range."""
    min_val = params.get("min")
    max_val = params.get("max")
    
    try:
        num_val = float(val) if "." in str(val) else int(val)
    except (ValueError, TypeError):
        if severity == "hard":
            fallback = min_val if min_val is not None else (max_val if max_val is not None else 0)
            return False, fallback, f"Cannot convert '{val}' to numeric. Coerced to fallback {fallback}."
        return False, val, f"Value '{val}' is not numeric."

    if min_val is not None and num_val < min_val:
        if severity == "hard":
            return False, min_val, f"Value {num_val} is less than min {min_val}. Clamped."
        return False, val, f"Value {num_val} violates soft range min {min_val}."

    if max_val is not None and num_val > max_val:
        if severity == "hard":
            return False, max_val, f"Value {num_val} is greater than max {max_val}. Clamped."
        return False, val, f"Value {num_val} violates soft range max {max_val}."

    return True, val, ""


def validate_and_resolve_length(val: Any, params: dict, severity: str) -> tuple[bool, Any, str]:
    """Truncates or pads string length."""
    val_str = str(val) if val is not None else ""
    min_len = params.get("min_length") or params.get("min")
    max_len = params.get("max_length") or params.get("max")

    if min_len is not None and len(val_str) < min_len:
        if severity == "hard":
            resolved = val_str.ljust(min_len, "X")
            return False, resolved, f"String length {len(val_str)} is less than min {min_len}. Padded."
        return False, val, f"String length violates soft min {min_len}."

    if max_len is not None and len(val_str) > max_len:
        if severity == "hard":
            resolved = val_str[:max_len]
            return False, resolved, f"String length {len(val_str)} is greater than max {max_len}. Truncated."
        return False, val, f"String length violates soft max {max_len}."

    return True, val, ""


def validate_and_resolve_regex(val: Any, params: dict, severity: str) -> tuple[bool, Any, str]:
    """Checks pattern match. Flags but does not try parsing unless simple matches apply."""
    pattern = params.get("pattern") or params.get("regex")
    if not pattern:
        return True, val, ""
    
    val_str = str(val) if val is not None else ""
    if not re.match(pattern, val_str):
        if severity == "hard":
            # Simple fallback generation logic if a replacement format is configured
            fallback = params.get("fallback") or "VALUE"
            return False, fallback, f"Value '{val_str}' doesn't match pattern. Fallback applied."
        return False, val, f"Value '{val_str}' doesn't match soft pattern."

    return True, val, ""


def validate_and_resolve_nullable(val: Any, params: dict, severity: str) -> tuple[bool, Any, str]:
    """Ensures non-nullable fields are populated."""
    is_nullable = params.get("nullable", True)
    if not is_nullable and (val is None or str(val).strip() == "" or str(val).lower() == "none"):
        if severity == "hard":
            fallback = params.get("default_value")
            if fallback is None:
                fallback = "N/A"
            return False, fallback, "Null value found in non-nullable column. Default applied."
        return False, val, "Null value in soft non-nullable column."
    return True, val, ""


def validate_and_resolve_enum(val: Any, params: dict, severity: str) -> tuple[bool, Any, str]:
    """Ensures value belongs to enum list."""
    allowed = params.get("allowed_values") or params.get("categories")
    if not allowed:
        return True, val, ""

    if val not in allowed:
        if severity == "hard":
            resolved = allowed[0]
            return False, resolved, f"Value '{val}' not in enum {allowed}. Coerced to '{resolved}'."
        return False, val, f"Value '{val}' violates soft enum constraint."
    return True, val, ""


def validate_and_resolve_numeric(val: Any, params: dict, severity: str) -> tuple[bool, Any, str]:
    """Coerces type to int or float."""
    is_float = params.get("float", False) or "." in str(val)
    try:
        if is_float:
            return True, float(val), ""
        else:
            return True, int(val), ""
    except (ValueError, TypeError):
        if severity == "hard":
            resolved = 0.0 if is_float else 0
            return False, resolved, f"Failed to coerce numeric type '{val}'. Coerced to {resolved}."
        return False, val, f"Type mismatch: '{val}' is not numeric."


def validate_and_resolve_date(val: Any, params: dict, severity: str) -> tuple[bool, Any, str]:
    """Checks and coerces date format."""
    date_format = params.get("format", "%Y-%m-%d")
    val_str = str(val).split("T")[0] if val else ""
    try:
        dt = datetime.strptime(val_str, date_format)
        return True, val_str, ""
    except ValueError:
        try:
            # Try parsing ISO timestamp format
            dt = datetime.fromisoformat(val_str)
            return True, dt.strftime(date_format), ""
        except ValueError:
            if severity == "hard":
                resolved = datetime.today().strftime(date_format)
                return False, resolved, f"Value '{val}' is not a valid date. Defaulted to today's date."
            return False, val, f"Invalid date format for value '{val}'."


def validate_and_resolve_boolean(val: Any, params: dict, severity: str) -> tuple[bool, Any, str]:
    """Coerces value to boolean."""
    if isinstance(val, bool):
        return True, val, ""
    val_str = str(val).strip().lower()
    if val_str in ["true", "1", "yes", "t", "y"]:
        return True, True, ""
    if val_str in ["false", "0", "no", "f", "n"]:
        return True, False, ""
    
    if severity == "hard":
        return False, False, f"Could not parse boolean from '{val}'. Defaulted to False."
    return False, val, f"Value '{val}' is not boolean."


def validate_and_resolve_string(val: Any, params: dict, severity: str) -> tuple[bool, Any, str]:
    """Coerces type to string."""
    if isinstance(val, str):
        return True, val, ""
    return True, str(val), ""


CONSTRAINT_VALIDATORS = {
    "range": validate_and_resolve_range,
    "length": validate_and_resolve_length,
    "regex": validate_and_resolve_regex,
    "nullable": validate_and_resolve_nullable,
    "enum": validate_and_resolve_enum,
    "numeric": validate_and_resolve_numeric,
    "date": validate_and_resolve_date,
    "boolean": validate_and_resolve_boolean,
    "string": validate_and_resolve_string,
}

# ============================================================
# CONSTRAINT RESOLVER
# ============================================================

def resolve_dataset_constraints(
    dataset: dict,
    blueprint: dict,
    custom_constraints: Optional[List[dict]] = None
) -> dict:
    """
    Applies configured constraints on the generated database tables (in-place).
    Tracks all adjustments in a detailed resolution log.
    """
    resolution_logs = []
    
    # 1. Gather all constraints
    # Structure: { sheet_name: { col_name: [ Constraint, ... ] } }
    sheet_constraints: Dict[str, Dict[str, List[Constraint]]] = {}
    
    # Extract from blueprint columns
    for sheet in blueprint.get("sheets", []):
        sheet_name = sheet.get("sheet_name")
        sheet_constraints[sheet_name] = {}
        for col in sheet.get("columns", []):
            col_name = col.get("name")
            sheet_constraints[sheet_name][col_name] = []
            
            # Map standard column parameters to constraints
            constraints_dict = col.get("constraints", {})
            
            # Unique
            if col.get("unique"):
                sheet_constraints[sheet_name][col_name].append(
                    Constraint(col_name, "unique", {}, "hard")
                )
            # Nullable
            if "nullable" in constraints_dict:
                sheet_constraints[sheet_name][col_name].append(
                    Constraint(col_name, "nullable", {"nullable": constraints_dict["nullable"], "default_value": col.get("default_value")}, "hard")
                )
            # Min/Max range
            if "min" in constraints_dict or "max" in constraints_dict:
                sheet_constraints[sheet_name][col_name].append(
                    Constraint(col_name, "range", {"min": constraints_dict.get("min"), "max": constraints_dict.get("max")}, "hard")
                )
            # Allowed categories (Enum)
            if "allowed_values" in constraints_dict:
                sheet_constraints[sheet_name][col_name].append(
                    Constraint(col_name, "enum", {"allowed_values": constraints_dict["allowed_values"]}, "hard")
                )
            elif "categories" in constraints_dict:
                sheet_constraints[sheet_name][col_name].append(
                    Constraint(col_name, "enum", {"allowed_values": constraints_dict["categories"]}, "hard")
                )
            # Regex pattern
            if "regex" in constraints_dict and constraints_dict["regex"]:
                sheet_constraints[sheet_name][col_name].append(
                    Constraint(col_name, "regex", {"pattern": constraints_dict["regex"]}, "hard")
                )
            # Format/Type constraints
            datatype = col.get("datatype", "string")
            if datatype in ["integer", "float"]:
                sheet_constraints[sheet_name][col_name].append(
                    Constraint(col_name, "numeric", {"float": (datatype == "float")}, "hard")
                )
            elif datatype == "date":
                sheet_constraints[sheet_name][col_name].append(
                    Constraint(col_name, "date", {}, "hard")
                )
            elif datatype == "boolean":
                sheet_constraints[sheet_name][col_name].append(
                    Constraint(col_name, "boolean", {}, "hard")
                )

    # Merge custom overrides
    if custom_constraints:
        for cc in custom_constraints:
            sheet_name = cc.get("sheet")
            col_name = cc.get("column")
            if sheet_name in sheet_constraints and col_name in sheet_constraints[sheet_name]:
                # Overwrite or append
                cons_obj = Constraint.from_dict(cc)
                # Filter out old constraint of same type
                sheet_constraints[sheet_name][col_name] = [
                    c for c in sheet_constraints[sheet_name][col_name]
                    if c.constraint_type != cons_obj.constraint_type
                ]
                sheet_constraints[sheet_name][col_name].append(cons_obj)

    # 2. Iterate and validate each table
    db_tables = dataset.get("dataset", dataset)
    
    for sheet_name, rows in db_tables.items():
        if sheet_name not in sheet_constraints:
            continue
        
        col_rules = sheet_constraints[sheet_name]
        
        # Track unique sets per column for uniqueness check
        column_value_sets: Dict[str, set] = {}
        for col_name, rules in col_rules.items():
            if any(r.constraint_type == "unique" for r in rules):
                column_value_sets[col_name] = set()

        for idx, row in enumerate(rows):
            for col_name, rules in col_rules.items():
                original_value = row.get(col_name)
                current_value = original_value

                for rule in rules:
                    # Uniqueness constraint is solved across rows
                    if rule.constraint_type == "unique":
                        if current_value in column_value_sets[col_name]:
                            if rule.severity == "hard":
                                # Generate replacement suffix
                                resolved_value = f"{current_value}_{idx}"
                                msg = f"Duplicate value '{current_value}' found. Appended index suffix."
                                resolution_logs.append({
                                    "sheet": sheet_name,
                                    "row_idx": idx,
                                    "column": col_name,
                                    "constraint": "unique",
                                    "severity": rule.severity,
                                    "original": original_value,
                                    "resolved": resolved_value,
                                    "status": "Resolved"
                                })
                                current_value = resolved_value
                                row[col_name] = resolved_value
                            else:
                                resolution_logs.append({
                                    "sheet": sheet_name,
                                    "row_idx": idx,
                                    "column": col_name,
                                    "constraint": "unique",
                                    "severity": rule.severity,
                                    "original": original_value,
                                    "resolved": current_value,
                                    "status": "Soft Warning"
                                })
                        column_value_sets[col_name].add(current_value)
                        continue

                    # General column-level constraint validators
                    validator = CONSTRAINT_VALIDATORS.get(rule.constraint_type)
                    if validator:
                        success, resolved, message = validator(current_value, rule.parameters, rule.severity)
                        if not success:
                            status = "Resolved" if rule.severity == "hard" else "Soft Warning"
                            resolution_logs.append({
                                "sheet": sheet_name,
                                "row_idx": idx,
                                "column": col_name,
                                "constraint": rule.constraint_type,
                                "severity": rule.severity,
                                "original": current_value,
                                "resolved": resolved,
                                "status": status
                            })
                            current_value = resolved
                            row[col_name] = resolved

    return {
        "dataset": db_tables,
        "logs": resolution_logs
    }

# ============================================================
# CONSTRAINT CONFIGURATION MANAGER
# ============================================================

class ConstraintManager:
    """Manages saving, loading, and listing of constraints configs on disk."""
    
    def __init__(self, storage_dir: Optional[str] = None):
        if storage_dir is None:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            self.storage_dir = os.path.join(current_dir, "constraints")
        else:
            self.storage_dir = storage_dir
            
        os.makedirs(self.storage_dir, exist_ok=True)
        self._cache: Dict[str, list] = {}
        self._load_all_from_disk()

    def _load_all_from_disk(self):
        try:
            for filename in os.listdir(self.storage_dir):
                if filename.endswith(".json"):
                    blueprint_id = filename.rsplit(".", 1)[0]
                    file_path = os.path.join(self.storage_dir, filename)
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            self._cache[blueprint_id] = json.load(f)
                    except Exception as e:
                        logger.warning(f"Failed to load constraints configuration {filename}: {e}")
        except Exception as e:
            logger.error(f"Error accessing constraints directory: {e}")

    def save_constraints(self, blueprint_id: str, constraints: List[dict]) -> None:
        """Saves custom constraint overrides to file."""
        self._cache[blueprint_id] = constraints
        file_path = os.path.join(self.storage_dir, f"{blueprint_id}.json")
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(constraints, f, indent=4, ensure_ascii=False)
            logger.info(f"Successfully saved constraints configuration for blueprint {blueprint_id}.")
        except Exception as e:
            logger.error(f"Failed to save constraints for blueprint {blueprint_id}: {e}")
            raise RuntimeError(f"Failed to write constraints to disk: {str(e)}")

    def get_constraints(self, blueprint_id: str) -> List[dict]:
        """Loads constraints config for a blueprint, returns empty list if none exist."""
        return self._cache.get(blueprint_id, [])

    def delete_constraints(self, blueprint_id: str) -> bool:
        """Deletes custom constraints overrides from disk."""
        if blueprint_id in self._cache:
            del self._cache[blueprint_id]
            file_path = os.path.join(self.storage_dir, f"{blueprint_id}.json")
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except Exception as e:
                    logger.error(f"Failed to delete constraints file {file_path}: {e}")
            return True
        return False
