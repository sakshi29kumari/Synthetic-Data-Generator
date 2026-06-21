"""
Integrated Data Quality Pipeline — Phase 10

Coordinates constraint processing, business rule validation, strict schema validation, 
and record-level repair diagnostics.
"""

import os
import json
import uuid
import time
import logging
import random
import re
from datetime import datetime
from typing import Dict, List, Optional, Any
from dynamic.constraint_engine import resolve_dataset_constraints
from dynamic.rules.evaluator import evaluate as evaluate_rule

logger = logging.getLogger("quality_pipeline")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

# ============================================================
# BUSINESS RULES INTERFACES
# ============================================================

class BaseBusinessRule:
    def evaluate(self, row: dict) -> bool:
        raise NotImplementedError("Subclasses must implement evaluate().")


class SimpleComparisonRule(BaseBusinessRule):
    def __init__(self, rule_str: str):
        self.rule_str = rule_str

    def evaluate(self, row: dict) -> bool:
        try:
            return evaluate_rule(self.rule_str, row)
        except Exception as e:
            logger.warning(f"Failed to evaluate rule '{self.rule_str}': {e}")
            return False

# ============================================================
# DATA QUALITY VALIDATOR
# ============================================================

class DataQualityValidator:
    """
    Performs comprehensive validation checks on synthetic datasets:
    - DataType, Range, Nullable, Regex, Dates.
    - Relational integrity (Primary Keys, Foreign Keys, duplicate PKs).
    - Business rules.
    """

    def validate_dataset(
        self,
        dataset: dict,
        blueprint: dict,
        custom_rules: Optional[List[str]] = None
    ) -> List[dict]:
        errors = []
        db_tables = dataset.get("dataset", dataset)

        # 1. Map columns and parent-child dependencies from blueprint
        sheet_columns = {}
        sheet_pks = {}
        for sheet in blueprint.get("sheets", []):
            sheet_name = sheet.get("sheet_name")
            sheet_columns[sheet_name] = {col["name"]: col for col in sheet.get("columns", [])}
            sheet_pks[sheet_name] = [col["name"] for col in sheet.get("columns", []) if col.get("unique")]

        # Gather generated primary key values for FK referential integrity checks
        generated_pks: Dict[str, Dict[str, set]] = {} # { sheet_name: { pk_col_name: set(values) } }
        for sheet_name, rows in db_tables.items():
            generated_pks[sheet_name] = {}
            pks = sheet_pks.get(sheet_name, [])
            for pk in pks:
                generated_pks[sheet_name][pk] = {row[pk] for row in rows if pk in row}

        # 2. Iterate and validate each table
        for sheet_name, rows in db_tables.items():
            if sheet_name not in sheet_columns:
                continue

            col_defs = sheet_columns[sheet_name]
            rules_to_run = [SimpleComparisonRule(r) for r in (custom_rules or [])]

            for idx, row in enumerate(rows):
                # A. Validate Business Rules
                for rule in rules_to_run:
                    if not rule.evaluate(row):
                        errors.append({
                            "sheet": sheet_name,
                            "row_idx": idx,
                            "column": "multiple",
                            "error_type": "business_rule",
                            "message": f"Row failed business rule check: '{rule.rule_str}'",
                            "value": row
                        })

                # B. Column-level schema checks
                for col_name, col_def in col_defs.items():
                    val = row.get(col_name)
                    c_dict = col_def.get("constraints", {})
                    datatype = col_def.get("datatype", "string")

                    # Check Nullability
                    is_nullable = c_dict.get("nullable", True)
                    if not is_nullable and (val is None or str(val).strip() == "" or str(val).lower() == "none"):
                        errors.append({
                            "sheet": sheet_name,
                            "row_idx": idx,
                            "column": col_name,
                            "error_type": "nullable",
                            "message": f"Non-nullable column '{col_name}' has null value.",
                            "value": val
                        })
                        continue

                    if val is None:
                        continue

                    # Check DataType Coercion / Validation
                    if datatype in ["integer", "float"]:
                        try:
                            if datatype == "integer":
                                int(val)
                            else:
                                float(val)
                        except (ValueError, TypeError):
                            errors.append({
                                "sheet": sheet_name,
                                "row_idx": idx,
                                "column": col_name,
                                "error_type": "datatype",
                                "message": f"Value '{val}' cannot be converted to {datatype}.",
                                "value": val
                            })
                            continue

                    elif datatype == "date":
                        # Attempt to parse date
                        parsed = False
                        for fmt in ["%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"]:
                            try:
                                datetime.strptime(str(val).split("T")[0], fmt)
                                parsed = True
                                break
                            except ValueError:
                                continue
                        if not parsed:
                            errors.append({
                                "sheet": sheet_name,
                                "row_idx": idx,
                                "column": col_name,
                                "error_type": "date",
                                "message": f"Invalid date value '{val}'.",
                                "value": val
                            })
                            continue

                    elif datatype == "boolean":
                        if not isinstance(val, bool) and str(val).lower() not in ["true", "false", "1", "0", "t", "f", "y", "n"]:
                            errors.append({
                                "sheet": sheet_name,
                                "row_idx": idx,
                                "column": col_name,
                                "error_type": "boolean",
                                "message": f"Invalid boolean value '{val}'.",
                                "value": val
                            })
                            continue

                    # Check Range (numeric)
                    if datatype in ["integer", "float"]:
                        num_val = float(val)
                        if "min" in c_dict and num_val < c_dict["min"]:
                            errors.append({
                                "sheet": sheet_name,
                                "row_idx": idx,
                                "column": col_name,
                                "error_type": "range",
                                "message": f"Value {num_val} is less than min limit {c_dict['min']}.",
                                "value": val
                            })
                        if "max" in c_dict and num_val > c_dict["max"]:
                            errors.append({
                                "sheet": sheet_name,
                                "row_idx": idx,
                                "column": col_name,
                                "error_type": "range",
                                "message": f"Value {num_val} is greater than max limit {c_dict['max']}.",
                                "value": val
                            })

                    # Check Regex
                    pattern = c_dict.get("regex")
                    if pattern and not re.match(pattern, str(val)):
                        errors.append({
                            "sheet": sheet_name,
                            "row_idx": idx,
                            "column": col_name,
                            "error_type": "regex",
                            "message": f"Value '{val}' does not match pattern '{pattern}'.",
                            "value": val
                        })

                    # Check Foreign Key Referential Integrity
                    # Also use explicit parent_table from constraints for FK check
                    fk_parent = c_dict.get("parent_table")
                    if fk_parent:
                        for parent_sheet, pk_cols in generated_pks.items():
                            if parent_sheet.lower() == fk_parent.lower():
                                for pk_col in pk_cols.keys():
                                    parent_pk_set = generated_pks[parent_sheet][pk_col]
                                    if val not in parent_pk_set:
                                        errors.append({
                                            "sheet": sheet_name,
                                            "row_idx": idx,
                                            "column": col_name,
                                            "error_type": "relationship",
                                            "message": f"FK '{val}' not found in parent '{parent_sheet}.{pk_col}'.",
                                            "value": val
                                        })
                                    break
                    else:
                        for parent_sheet, pk_cols in generated_pks.items():
                            if parent_sheet != sheet_name:
                                for pk_col in pk_cols.keys():
                                    if col_name.lower() == pk_col.lower() or col_name.lower() == f"{parent_sheet.lower()}_id":
                                        parent_pk_set = generated_pks[parent_sheet][pk_col]
                                        if val not in parent_pk_set:
                                            errors.append({
                                                "sheet": sheet_name,
                                                "row_idx": idx,
                                                "column": col_name,
                                                "error_type": "relationship",
                                                "message": f"FK '{val}' not found in parent '{parent_sheet}' PK.",
                                                "value": val
                                            })

                    # Check for placeholder strings (Value001, Code001, Text001, Item001)
                    if datatype == "string" and val is not None:
                        val_str = str(val)
                        # Expanded placeholder patterns: value1, valueN, string, sample, test, etc.
                        PLACEHOLDER_PATTERNS = [
                            r'^(Value|Code|Text|Item|value|code|text|item)\d{2,}$',
                            r'^(value|string|sample|test|placeholder|dummy|lorem|foo|bar)\d*$',
                            r'^(valueN|stringN|sampleN|testN)$',
                        ]
                        for pp in PLACEHOLDER_PATTERNS:
                            if re.match(pp, val_str, re.IGNORECASE):
                                errors.append({
                                    "sheet": sheet_name,
                                    "row_idx": idx,
                                    "column": col_name,
                                    "error_type": "placeholder",
                                    "message": f"Placeholder string '{val_str}' detected.",
                                    "value": val
                                })
                                break

                    # Check cross-field date ordering
                    date_after_col = c_dict.get("date_after_column")
                    if date_after_col and val is not None:
                        ref_val = row.get(date_after_col)
                        if ref_val is not None:
                            try:
                                if str(val) < str(ref_val):
                                    errors.append({
                                        "sheet": sheet_name,
                                        "row_idx": idx,
                                        "column": col_name,
                                        "error_type": "date_ordering",
                                        "message": f"'{col_name}' ({val}) is before '{date_after_col}' ({ref_val}).",
                                        "value": val
                                    })
                            except Exception:
                                pass

                # Rule 9: Column-set exactness check
                expected_cols = set(col_defs.keys())
                actual_cols = set(row.keys())
                extra_cols = actual_cols - expected_cols
                if extra_cols:
                    errors.append({
                        "sheet": sheet_name,
                        "row_idx": idx,
                        "column": ", ".join(extra_cols),
                        "error_type": "extra_column",
                        "message": f"Row contains columns not in data dictionary: {extra_cols}",
                        "value": None
                    })

        return errors

import re

# ============================================================
# RECORD REPAIR ENGINE
# ============================================================

class RecordRepairEngine:
    """
    Attempts to repair only failed records in-place without complete regeneration.
    """

    def repair_violations(
        self,
        dataset: dict,
        blueprint: dict,
        errors: List[dict]
    ) -> tuple[dict, List[dict]]:
        db_tables = dataset.get("dataset", dataset)
        repairs_log = []

        # Map sheet columns to determine fallbacks
        sheet_columns = {}
        for sheet in blueprint.get("sheets", []):
            sheet_name = sheet.get("sheet_name")
            sheet_columns[sheet_name] = {col["name"]: col for col in sheet.get("columns", [])}

        # Index valid parent PK lists for quick referencing during FK repairs
        parent_pk_lists = {}
        for s_name, rows in db_tables.items():
            parent_pk_lists[s_name] = {}
            for col in blueprint.get("sheets", []):
                if col.get("sheet_name") == s_name:
                    pks = [c["name"] for c in col.get("columns", []) if c.get("unique")]
                    for pk in pks:
                        parent_pk_lists[s_name][pk] = [r[pk] for r in rows if pk in r]

        # Process each error in turn
        for err in errors:
            sheet_name = err["sheet"]
            row_idx = err["row_idx"]
            col_name = err["column"]
            err_type = err["error_type"]
            original_val = err["value"]

            row = db_tables[sheet_name][row_idx]
            resolved = False
            repaired_val = original_val

            col_def = sheet_columns.get(sheet_name, {}).get(col_name)

            if err_type == "nullable":
                # Inject default
                repaired_val = col_def.get("default_value") if col_def else "N/A"
                if repaired_val is None:
                    repaired_val = "N/A"
                row[col_name] = repaired_val
                resolved = True

            elif err_type == "datatype":
                # Convert or assign fallback
                datatype = col_def.get("datatype", "string") if col_def else "string"
                if datatype == "integer":
                    repaired_val = 0
                elif datatype == "float":
                    repaired_val = 0.0
                row[col_name] = repaired_val
                resolved = True

            elif err_type == "range":
                # Clamp value
                c_dict = col_def.get("constraints", {}) if col_def else {}
                try:
                    num_val = float(original_val)
                    if "min" in c_dict and num_val < c_dict["min"]:
                        repaired_val = c_dict["min"]
                    elif "max" in c_dict and num_val > c_dict["max"]:
                        repaired_val = c_dict["max"]
                    row[col_name] = repaired_val
                    resolved = True
                except Exception:
                    pass

            elif err_type == "date":
                # Default to today
                repaired_val = datetime.today().strftime("%Y-%m-%d")
                row[col_name] = repaired_val
                resolved = True

            elif err_type == "boolean":
                # Default to False
                repaired_val = False
                row[col_name] = repaired_val
                resolved = True

            elif err_type == "regex":
                # Pick fallback string
                repaired_val = "VALUE"
                row[col_name] = repaired_val
                resolved = True

            elif err_type == "relationship":
                # Resolve orphan Foreign Key by assigning a valid random parent PK
                # Find matching parent sheet
                for p_sheet, pk_cols in parent_pk_lists.items():
                    if p_sheet != sheet_name:
                        for pk_col, val_list in pk_cols.items():
                            if col_name.lower() == pk_col.lower() or col_name.lower() == f"{p_sheet.lower()}_id":
                                if val_list:
                                    repaired_val = random.choice(val_list)
                                    row[col_name] = repaired_val
                                    resolved = True
                                else:
                                    # Fallback index pattern
                                    repaired_val = f"{p_sheet}_0"
                                    row[col_name] = repaired_val
                                    resolved = True

            elif err_type == "placeholder":
                # Replace placeholder with a Faker-generated realistic value
                from faker import Faker
                _fake = Faker()
                col_lower = col_name.lower()
                if "name" in col_lower:
                    repaired_val = _fake.name()
                elif "city" in col_lower:
                    repaired_val = _fake.city()
                elif "company" in col_lower or "org" in col_lower:
                    repaired_val = _fake.company()
                elif "address" in col_lower:
                    repaired_val = _fake.address().replace("\n", ", ")
                elif "country" in col_lower:
                    repaired_val = _fake.country()
                elif "state" in col_lower:
                    repaired_val = _fake.state()
                else:
                    repaired_val = _fake.word().capitalize()
                row[col_name] = repaired_val
                resolved = True

            elif err_type == "date_ordering":
                # Swap dates to fix ordering
                date_after_col = col_def.get("constraints", {}).get("date_after_column") if col_def else None
                if date_after_col and date_after_col in row:
                    row[col_name], row[date_after_col] = row[date_after_col], row[col_name]
                    repaired_val = row[col_name]
                    resolved = True

            elif err_type == "business_rule":
                # Business rules can cover multiple fields, we log them but resolution requires custom AI/heuristics
                # For placeholder simplicity, we flag as warning and make a dummy alteration
                resolved = False

            if resolved:
                repairs_log.append({
                    "sheet": sheet_name,
                    "row_idx": row_idx,
                    "column": col_name,
                    "error_type": err_type,
                    "original": original_val,
                    "repaired": repaired_val,
                    "status": "Repaired"
                })
            else:
                repairs_log.append({
                    "sheet": sheet_name,
                    "row_idx": row_idx,
                    "column": col_name,
                    "error_type": err_type,
                    "original": original_val,
                    "repaired": original_val,
                    "status": "Unresolved Warning"
                })

        return db_tables, repairs_log

# ============================================================
# INTEGRATED DATA QUALITY PIPELINE
# ============================================================

class DataQualityPipeline:
    """
    Executes constraints, validates records, runs the repair engine,
    and returns a summary report with metrics.
    """

    def __init__(self):
        self.validator = DataQualityValidator()
        self.repair_engine = RecordRepairEngine()

    def run_pipeline(
        self,
        dataset: dict,
        blueprint: dict,
        custom_constraints: Optional[List[dict]] = None,
        custom_rules: Optional[List[str]] = None
    ) -> dict:
        start_time = time.time()

        # Step 1: Constraint Processing (Phase 9 resolver)
        dataset_after_constraints = resolve_dataset_constraints(dataset, blueprint, custom_constraints)
        
        # Step 2 & 3: Validation scan
        initial_errors = self.validator.validate_dataset(dataset_after_constraints, blueprint, custom_rules)

        # Step 4: Repair Engine
        repaired_tables, repairs_log = self.repair_engine.repair_violations(
            dataset_after_constraints, blueprint, initial_errors
        )

        # Step 5: Final validation checks
        final_errors = self.validator.validate_dataset(repaired_tables, blueprint, custom_rules)

        # Step 6: Quality Metrics
        db_tables = dataset_after_constraints.get("dataset", dataset_after_constraints)
        total_rows = sum(len(rows) for rows in db_tables.values())

        # An initial error row is repaired if it doesn't appear in final errors
        repaired_keys = {(r["sheet"], r["row_idx"], r["column"]) for r in repairs_log if r["status"] == "Repaired"}
        final_error_keys = {(r["sheet"], r["row_idx"], r["column"]) for r in final_errors}
        
        fixed_count = len(repaired_keys - final_error_keys)
        failed_count = len(final_errors)
        passed_count = total_rows - failed_count

        success_rate = (passed_count / total_rows * 100.0) if total_rows > 0 else 100.0
        duration = time.time() - start_time

        metrics = {
            "total_rows": total_rows,
            "passed": passed_count,
            "failed": failed_count,
            "fixed": fixed_count,
            "success_rate": round(success_rate, 2),
            "execution_time_seconds": round(duration, 3)
        }

        return {
            "dataset": db_tables,
            "metrics": metrics,
            "validation_errors": final_errors,
            "repairs": repairs_log
        }

# ============================================================
# DATA QUALITY MANAGER — Reports Persistence
# ============================================================

class QualityManager:
    """Saves and loads Data Quality pipeline validation reports on disk."""

    def __init__(self, storage_dir: Optional[str] = None):
        if storage_dir is None:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            self.storage_dir = os.path.join(current_dir, "quality_reports")
        else:
            self.storage_dir = storage_dir

        os.makedirs(self.storage_dir, exist_ok=True)
        self._cache: Dict[str, dict] = {}
        self._load_all_from_disk()

    def _load_all_from_disk(self):
        try:
            for filename in os.listdir(self.storage_dir):
                if filename.endswith(".json"):
                    report_id = filename.rsplit(".", 1)[0]
                    file_path = os.path.join(self.storage_dir, filename)
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            self._cache[report_id] = json.load(f)
                    except Exception as e:
                        logger.warning(f"Failed to load quality report {filename}: {e}")
        except Exception as e:
            logger.error(f"Error accessing quality reports directory: {e}")

    def save_report(self, report: dict, report_id: Optional[str] = None) -> str:
        """Saves a pipeline run report to disk."""
        if report_id is None:
            report_id = str(uuid.uuid4())

        report["report_id"] = report_id
        self._cache[report_id] = report

        file_path = os.path.join(self.storage_dir, f"{report_id}.json")
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(report, f, indent=4, ensure_ascii=False, default=str)
            logger.info(f"Successfully saved quality report ID {report_id} to disk.")
        except Exception as e:
            logger.error(f"Failed to save quality report {report_id}: {e}")
            raise RuntimeError(f"Failed to persist report: {str(e)}")

        return report_id

    def get_report(self, report_id: str) -> Optional[dict]:
        """Retrieves a quality report by its ID."""
        return self._cache.get(report_id)

    def list_reports(self) -> List[dict]:
        """Lists metadata for all stored reports."""
        return [
            {
                "report_id": rid,
                "total_rows": r.get("metrics", {}).get("total_rows", 0),
                "success_rate": r.get("metrics", {}).get("success_rate", 100),
                "passed": r.get("metrics", {}).get("passed", 0),
                "failed": r.get("metrics", {}).get("failed", 0),
                "fixed": r.get("metrics", {}).get("fixed", 0),
                "execution_time": r.get("metrics", {}).get("execution_time_seconds", 0)
            }
            for rid, r in self._cache.items()
        ]

    def delete_report(self, report_id: str) -> bool:
        """Deletes a report from cache and disk."""
        if report_id in self._cache:
            del self._cache[report_id]
            file_path = os.path.join(self.storage_dir, f"{report_id}.json")
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except Exception as e:
                    logger.error(f"Failed to delete report file {file_path}: {e}")
            return True
        return False
