import io
import os
import json
import uuid
import logging
import re
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any
import pandas as pd
import numpy as np
import pypdf
from dynamic.datatype_normalizer import normalize_datatype

# Setup local logger
logger = logging.getLogger("schema_reader")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

# Custom Exceptions
class SchemaParserError(Exception):
    """Base exception class for schema parser module."""
    pass

class UnsupportedFormatError(SchemaParserError):
    """Raised when the file format is not supported."""
    pass

class InvalidFileError(SchemaParserError):
    """Raised when the file is empty, corrupted, or unparseable."""
    pass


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



def infer_field_type(series: pd.Series, col_name: str) -> Dict[str, Any]:
    import re
    name_lower = col_name.lower()
    
    # Check if all values are null/empty
    if series.isnull().all():
        return {"name": col_name, "type": "static", "static_value": ""}
        
    # Drop nulls for checking
    non_nulls = series.dropna()
    if non_nulls.empty:
        return {"name": col_name, "type": "static", "static_value": ""}

    words = name_lower.replace("_", " ").replace("-", " ").split()

    # 1. Semantic Dictionary Matching
    sem_mapping = {
        "phone": ("faker", "phone_generator"),
        "mobile": ("faker", "phone_generator"),
        "contact": ("faker", "phone_generator"),
        "contact_no": ("faker", "phone_generator"),
        "telephone": ("faker", "phone_generator"),
        "tel": ("faker", "phone_generator"),
        
        "email": ("faker", "email_generator"),
        "email_id": ("faker", "email_generator"),
        "email_address": ("faker", "email_generator"),
        
        "city": ("faker", "city_generator"),
        "town": ("faker", "city_generator"),
        
        "name": ("faker", "name_generator"),
        "first_name": ("faker", "name_generator"),
        "last_name": ("faker", "name_generator"),
        "full_name": ("faker", "name_generator"),
        "given_name": ("faker", "name_generator"),
        "surname": ("faker", "name_generator"),
        
        "country": ("faker", "country_generator"),
        
        "state": ("faker", "state_generator"),
        "province": ("faker", "state_generator"),
        "region": ("faker", "state_generator"),
        
        "address": ("faker", "address_generator"),
        "addr": ("faker", "address_generator"),
        
        "employee_id": ("faker", "employee_id_generator"),
        "emp_id": ("faker", "employee_id_generator"),
        "staff_id": ("faker", "employee_id_generator"),
        "emp_no": ("faker", "employee_id_generator"),
        
        "customer_id": ("faker", "customer_id_generator"),
        "cust_id": ("faker", "customer_id_generator"),
        "client_id": ("faker", "customer_id_generator"),
    }

    matched_sem = None
    matched_key = None
    if name_lower in sem_mapping:
        matched_sem = sem_mapping[name_lower]
        matched_key = name_lower
    else:
        for key in sem_mapping:
            if key in words or name_lower == key or name_lower.endswith(f"_{key}") or name_lower.startswith(f"{key}_"):
                matched_sem = sem_mapping[key]
                matched_key = key
                break

    if matched_sem:
        logger.debug(f"Column: {col_name} - matched sem {matched_key}")
        return {
            "name": col_name,
            "type": matched_sem[0],
            "faker_type": matched_sem[1]
        }

    # 2. Special Field Check
    special_fields = {
        "phone", "mobile", "contact", "contact_no", "telephone", "fax",
        "zipcode", "postal_code", "pin_code", "aadhaar", "pan", "passport",
        "employee_id", "customer_id", "patient_id", "order_id", "invoice_id",
        "account_number", "claim_id", "policy_number", "transaction_id",
        "reference_id", "tracking_id", "vehicle_number", "registration_number",
        "license_number"
    }
    is_special = name_lower in special_fields or any(w in special_fields for w in words)

    # 3. Pattern Detection
    non_null_strs = non_nulls.astype(str).str.strip()
    pattern_regex = re.compile(r'^([A-Z]{3})(-?)(\d+)$')
    all_match = True
    matches = []
    for val in non_null_strs:
        m = pattern_regex.match(val)
        if m:
            matches.append(m)
        else:
            all_match = False
            break
            
    if all_match and len(non_null_strs) > 0:
        prefix = matches[0].group(1)
        sep = matches[0].group(2)
        digits = matches[0].group(3)
        digit_len = len(digits)
        pattern_val = f"{prefix}{sep}" + ("#" * digit_len)
        try:
            seq_start = min(int(m.group(3)) for m in matches)
        except:
            seq_start = 1001
            
        return {
            "name": col_name,
            "type": "pattern",
            "pattern_value": pattern_val,
            "seq_start": seq_start
        }

    # 4. Category Detection
    category_words = {
        "gender", "status", "department", "priority", "blood_group", 
        "marital_status", "payment_status", "employment_type"
    }
    is_category_word = name_lower in category_words or any(w in category_words for w in words)
    unique_count = non_nulls.nunique()
    unique_vals = [str(x) for x in non_nulls.unique()[:15]]
    is_numeric_type = pd.api.types.is_numeric_dtype(non_nulls)
    if is_category_word or (unique_count <= 15 and not is_numeric_type):
        return {
            "name": col_name,
            "type": "category",
            "values": unique_vals
        }

    # 5. Date Detection
    is_datetime = False
    try:
        if not pd.api.types.is_numeric_dtype(non_nulls):
            pd.to_datetime(non_nulls, errors='raise')
            is_datetime = True
    except Exception:
        pass
        
    if is_datetime:
        converted = pd.to_datetime(non_nulls, errors='coerce').dropna()
        if not converted.empty:
            start_date = converted.min().strftime("%Y-%m-%d")
            end_date = converted.max().strftime("%Y-%m-%d")
            return {
                "name": col_name,
                "type": "date",
                "format": "%Y-%m-%d",
                "start_date": start_date,
                "end_date": end_date
            }

    # 6. Numeric Detection
    is_identifier = is_special or any(w in ("id", "no", "num", "number", "code", "key") for w in words)
    if pd.api.types.is_numeric_dtype(non_nulls) and not is_identifier:
        min_v = float(non_nulls.min())
        max_v = float(non_nulls.max())
        is_int = pd.api.types.is_integer_dtype(non_nulls) or all(float(x).is_integer() for x in non_nulls)
        
        if is_int:
            return {
                "name": col_name,
                "type": "numeric",
                "distribution": "integer",
                "min_value": int(min_v),
                "max_value": int(max_v)
            }
        else:
            return {
                "name": col_name,
                "type": "numeric",
                "distribution": "uniform",
                "min_value": round(min_v, 2),
                "max_value": round(max_v, 2)
            }

    # 7. Faker Detection
    allowed_fakers = {
        "name", "first_name", "last_name", "email", "phone", "city", "state", 
        "country", "address", "company", "job", "website", "uuid"
    }
    matched_faker = None
    for key in allowed_fakers:
        if key == name_lower or key in words:
            matched_faker = key
            break
            
    if matched_faker:
        return {
            "name": col_name,
            "type": "faker",
            "faker_type": matched_faker
        }

    # 8. Fallback
    return {
        "name": col_name,
        "type": "faker",
        "faker_type": "generic_string_generator"
    }


def infer_column_datatype(series: pd.Series) -> str:
    """
    Infers the datatype of a pandas Series, classifying into:
    'integer', 'float', 'string', 'date', 'boolean', or 'unknown'.
    """
    non_nulls = series.dropna()
    if non_nulls.empty:
        return "unknown"

    # Check for Boolean
    unique_vals = set(non_nulls.unique())
    bool_like_strings = {'true', 'false', 't', 'f', 'yes', 'no', 'y', 'n'}
    str_unique_vals = {str(v).strip().lower() for v in unique_vals}
    
    if unique_vals.issubset({True, False}) or str_unique_vals.issubset(bool_like_strings):
        return "boolean"

    # Check for Datetime / Date
    is_datetime_dtype = pd.api.types.is_datetime64_any_dtype(series)
    if is_datetime_dtype:
        return "date"

    if series.dtype == object or pd.api.types.is_string_dtype(series):
        sample_str = non_nulls.astype(str).str.strip()
        date_pattern_1 = r'^\d{2,4}[-/]\d{1,2}[-/]\d{1,2}'
        date_pattern_2 = r'^\d{1,2}[-/]\d{1,2}[-/]\d{2,4}'
        matches = sample_str.str.match(date_pattern_1) | sample_str.str.match(date_pattern_2)
        if matches.mean() > 0.8:
            try:
                pd.to_datetime(non_nulls, errors='raise')
                return "date"
            except (ValueError, TypeError):
                pass

    # Check for Integer / Numeric
    if pd.api.types.is_integer_dtype(series):
        return "integer"

    if pd.api.types.is_float_dtype(series):
        if (non_nulls % 1 == 0).all():
            return "integer"
        return "float"

    try:
        cleaned_str = non_nulls.astype(str).str.strip()
        if cleaned_str.str.match(r'^[+-]?\d+$').all():
            pd.to_numeric(non_nulls, errors='raise', downcast='integer')
            return "integer"
    except (ValueError, TypeError):
        pass

    try:
        numeric_vals = pd.to_numeric(non_nulls, errors='raise')
        if (numeric_vals % 1 == 0).all():
            return "integer"
        return "float"
    except (ValueError, TypeError):
        pass

    return "string"


def extract_column_metadata(series: pd.Series, order: int) -> dict:
    """
    Analyzes a pandas Series to extract schema information, preserving column order,
    original column name exactly, sample values, and constraints (nullability, uniqueness, etc.)
    """
    non_nulls = series.dropna()
    is_empty = non_nulls.empty

    datatype = infer_column_datatype(series)
    datatype = normalize_datatype(datatype)

    sample_values = []
    for val in non_nulls.head(5):
        if isinstance(val, (np.integer, int)):
            sample_values.append(int(val))
        elif isinstance(val, (np.floating, float)):
            sample_values.append(float(val))
        elif isinstance(val, (np.bool_, bool)):
            sample_values.append(bool(val))
        elif pd.api.types.is_datetime64_any_dtype(series) or hasattr(val, 'isoformat'):
            sample_values.append(val.isoformat())
        else:
            sample_values.append(str(val))

    constraints = {
        "nullable": bool(series.isnull().any()),
        "unique": bool(series.nunique() == len(non_nulls)) if not is_empty else False
    }

    if not is_empty:
        try:
            if datatype == "integer":
                constraints["min"] = int(non_nulls.min())
                constraints["max"] = int(non_nulls.max())
            elif datatype == "float":
                constraints["min"] = float(non_nulls.min())
                constraints["max"] = float(non_nulls.max())
            elif datatype == "date":
                parsed_dates = pd.to_datetime(non_nulls, errors='coerce').dropna()
                if not parsed_dates.empty:
                    constraints["start_date"] = parsed_dates.min().isoformat()
                    constraints["end_date"] = parsed_dates.max().isoformat()
            elif datatype == "string":
                lengths = non_nulls.astype(str).str.len()
                constraints["min_length"] = int(lengths.min())
                constraints["max_length"] = int(lengths.max())
                
                unique_count = series.nunique()
                if 1 < unique_count <= 15 and unique_count < 0.5 * len(series):
                    constraints["categories"] = [str(v) for v in non_nulls.unique()]
        except Exception as e:
            logger.warning(f"Error computing boundaries for column {series.name}: {e}")

    col_name = str(series.name) if series.name is not None else f"col_{order}"
    col_name = normalize_column_name(col_name)

    return {
        "name": col_name,
        "datatype": datatype,
        "order": order,
        "sample_values": sample_values,
        "description": None,
        "constraints": constraints
    }


def extract_tables_from_pdf_text(text: str) -> List[pd.DataFrame]:
    """
    Heuristically identifies and parses tabular segments from raw PDF page text.
    Groups contiguous lines with the same split columns count.
    """
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    tables = []
    
    current_table_rows = []
    current_col_count = -1
    
    for line in lines:
        tokens = re.split(r'\s{2,}|\t', line)
        tokens = [t.strip() for t in tokens if t.strip()]
        
        if len(tokens) >= 2:
            if current_col_count == -1:
                current_col_count = len(tokens)
                current_table_rows.append(tokens)
            elif len(tokens) == current_col_count:
                current_table_rows.append(tokens)
            else:
                if len(current_table_rows) >= 2:
                    try:
                        df = pd.DataFrame(current_table_rows[1:], columns=current_table_rows[0])
                        tables.append(df)
                    except Exception as e:
                        logger.warning(f"Failed to create DataFrame from PDF segment: {e}")
                current_table_rows = [tokens]
                current_col_count = len(tokens)
        else:
            if len(current_table_rows) >= 2:
                try:
                    df = pd.DataFrame(current_table_rows[1:], columns=current_table_rows[0])
                    tables.append(df)
                except Exception as e:
                    logger.warning(f"Failed to create DataFrame from PDF segment: {e}")
            current_table_rows = []
            current_col_count = -1
            
    if len(current_table_rows) >= 2:
        try:
            df = pd.DataFrame(current_table_rows[1:], columns=current_table_rows[0])
            tables.append(df)
        except Exception as e:
            logger.warning(f"Failed to create DataFrame from final PDF segment: {e}")
            
    return tables


# --- Reusable Parser Interface ---

class BaseParser(ABC):
    @abstractmethod
    def parse(self, file_content: bytes, filename: str = "") -> dict:
        """Parses the document contents and returns a standardized, normalized schema dictionary."""
        pass


def normalize_pattern_template(pattern: str) -> str:
    if not pattern:
        return ""
    
    # Replace any sequence of # with {seq:length}
    def replace_hashes(match):
        return f"{{seq:{len(match.group(0))}}}"
    
    # Replace any sequence of X (case-insensitive) with {seq:length}
    def replace_xs(match):
        return f"{{seq:{len(match.group(0))}}}"
    
    pattern = re.sub(r'#+', replace_hashes, pattern)
    pattern = re.sub(r'[xX]+', replace_xs, pattern)
    return pattern


def normalize_column_name(name: str) -> str:
    if not name:
        return "column"
    # Trim, convert to lowercase
    s = name.strip().lower()
    # Replace spaces, hyphens, and multiple underscores with a single underscore
    s = re.sub(r'[\s\-]+', '_', s)
    # Remove any character that is not alphanumeric or underscore
    s = re.sub(r'[^a-z0-9_]', '', s)
    # Strip leading/trailing underscores
    s = s.strip('_')
    return s if s else "column"


def parse_description_metadata(description: str) -> dict:
    if not description:
        return {}
    
    metadata = {}
    desc_clean = str(description).strip()

    # 1. Categories / Enumerations
    cat_match = re.search(
        r'(?:allowed\s+values|categories|values|options|enumeration|enum|choices)\s*[:=\-\s]\s*([^.\n]+)',
        desc_clean,
        re.IGNORECASE
    )
    if cat_match:
        vals = [v.strip() for v in re.split(r'[,;]', cat_match.group(1)) if v.strip()]
        cleaned_vals = []
        for val in vals:
            v_clean = val.strip('[]{}()\'" ')
            if v_clean:
                cleaned_vals.append(v_clean)
        if cleaned_vals:
            metadata["categories"] = cleaned_vals

    # Fallback key-value categories (e.g. M=Male, F=Female, U=Unknown or I=Inpatient, O=Outpatient)
    if "categories" not in metadata:
        kv_matches = re.findall(r'\b([a-zA-Z0-9_]{1,10})\s*=\s*([a-zA-Z0-9_\s\-]{1,20})\b', desc_clean)
        if kv_matches and len(kv_matches) >= 2:
            metadata["categories"] = [k.strip() for k, v in kv_matches]
            metadata["category_mapping"] = {k.strip(): v.strip() for k, v in kv_matches}
        else:
            kv_colon = re.findall(r'\b([a-zA-Z0-9_]{1,5})\s*[:=-]\s*([a-zA-Z0-9_\s\-]{1,15})\b', desc_clean)
            if kv_colon and len(kv_colon) >= 2:
                valid_kv = []
                for k, v in kv_colon:
                    k_s = k.strip()
                    v_s = v.strip()
                    if k_s.lower() not in ["pattern", "format", "fk", "references", "join", "joins", "on", "to"] and len(k_s) >= 1:
                        valid_kv.append((k_s, v_s))
                if len(valid_kv) >= 2:
                    metadata["categories"] = [k for k, _ in valid_kv]
                    metadata["category_mapping"] = {k: v for k, v in valid_kv}

    # Year check: if all categories are 4-digit years, convert to date range instead of categories
    if "categories" in metadata:
        all_years = all(re.match(r'^(19|20)\d{2}$', str(v).strip()) for v in metadata["categories"])
        if all_years:
            years = sorted([int(str(v).strip()) for v in metadata["categories"]])
            metadata["start_date"] = f"{years[0]}-01-01T00:00:00"
            metadata["end_date"] = f"{years[-1]}-12-31T00:00:00"
            del metadata["categories"]
            if "category_mapping" in metadata:
                del metadata["category_mapping"]

    # 2. Date formats
    date_match = re.search(
        r'(?:date\s+format|date_format)\s*[:=\-\s]\s*([a-zA-Z\-/._%]+)',
        desc_clean,
        re.IGNORECASE
    )
    if date_match:
        fmt_val = date_match.group(1).strip()
        metadata["date_format"] = fmt_val
    else:
        # Only match standalone "format:" if value looks like a date format (contains Y/M/D/y/m/d)
        date_match_2 = re.search(
            r'(?:format)\s*[:=\-\s]\s*([a-zA-Z\-/._%]+)',
            desc_clean,
            re.IGNORECASE
        )
        if date_match_2:
            fmt_val = date_match_2.group(1).strip()
            if any(c in fmt_val.lower() for c in ['yyyy', 'mm', 'dd', '%y', '%m', '%d']):
                metadata["date_format"] = fmt_val
    
    # 3. Master table joins / Relationships
    join_match_1 = re.search(
        r'(?:joins?\s+to|fk\s+to|foreign\s+key\s+to|references|link\s+to|parent\s+table)\s+([a-zA-Z0-9_]+)\s+on\s+([a-zA-Z0-9_]+)',
        desc_clean,
        re.IGNORECASE
    )
    join_match_2 = re.search(
        r'(?:joins?\s+to|fk\s+to|foreign\s+key\s+to|references|link\s+to|parent\s+table)\s+([a-zA-Z0-9_]+)\.([a-zA-Z0-9_]+)',
        desc_clean,
        re.IGNORECASE
    )
    join_match_3 = re.search(
        r'(?:joins?\s+to|fk\s+to|foreign\s+key\s+to|references|link\s+to|parent\s+table)\s+([a-zA-Z0-9_]+)\(([a-zA-Z0-9_]+)\)',
        desc_clean,
        re.IGNORECASE
    )
    
    if join_match_1:
        metadata["parent_table"] = join_match_1.group(1).strip()
        metadata["parent_field"] = join_match_1.group(2).strip()
    elif join_match_2:
        metadata["parent_table"] = join_match_2.group(1).strip()
        metadata["parent_field"] = join_match_2.group(2).strip()
    elif join_match_3:
        metadata["parent_table"] = join_match_3.group(1).strip()
        metadata["parent_field"] = join_match_3.group(2).strip()
    else:
        # Fallback to general join matching without target field (e.g. Join to Marital Status Master)
        join_match_4 = re.search(
            r'(?:joins?\s+to|fk\s+to|foreign\s+key\s+to|references|link\s+to|lookup\s+in|parent\s+table)\s+([a-zA-Z0-9_\s\-]+)',
            desc_clean,
            re.IGNORECASE
        )
        if join_match_4:
            ref_table = join_match_4.group(1).strip()
            ref_table = re.split(r'[,.;\(\)]', ref_table)[0].strip()
            ref_table = re.split(r'\s+on\b', ref_table, flags=re.IGNORECASE)[0].strip()
            if ref_table.lower() not in ["the", "a", "an", "this", "table"]:
                metadata["parent_table"] = ref_table

    # 4. Pattern fields
    pattern_match = re.search(
        r'(?:pattern|format)\s*[:=\-\s]\s*([a-zA-Z0-9_\-#\[\]\{\}\\/]+)',
        desc_clean,
        re.IGNORECASE
    )
    if pattern_match:
        p_val = pattern_match.group(1).strip()
        if "yyyy" not in p_val.lower() and "dd" not in p_val.lower() and "mm" not in p_val.lower():
            metadata["pattern_value"] = p_val

    # 5. Lookup / Code field detection
    if any(w in desc_clean.lower() for w in ["code", "lookup", "ref", "join", "link"]):
        metadata["is_lookup"] = True
        metadata["is_code"] = True

    # 6. Uniqueness detection
    if "unique" in desc_clean.lower():
        metadata["unique"] = True

    # 6b. E.g. list parser — extract example values like "e.g. Male, Female, Unknown"
    if "categories" not in metadata:
        eg_match = re.search(
            r'(?:e\.g\.?|eg\.?|for\s+example|such\s+as|like)\s*[,:]?\s*([^.\n]+)',
            desc_clean,
            re.IGNORECASE
        )
        if eg_match:
            raw_eg = eg_match.group(1).strip()
            # Split by comma, semicolon, slash, or " or "
            eg_vals = re.split(r'[,;/]|\s+or\s+', raw_eg)
            cleaned_eg = []
            for v in eg_vals:
                v_clean = v.strip().strip('[]{}()\'\" ')
                # Stop at sentence boundaries or overly long tokens
                if v_clean and len(v_clean) <= 50 and v_clean.lower() not in ['etc', 'etc.', '...']:
                    cleaned_eg.append(v_clean)
            # Skip if all values look like ID patterns (e.g. P001, ORD100)
            if len(cleaned_eg) >= 2:
                all_id_like = all(re.match(r'^[A-Z]{1,6}\d{2,}$', v) for v in cleaned_eg)
                all_years = all(re.match(r'^(19|20)\d{2}$', str(v).strip()) for v in cleaned_eg)
                if all_years:
                    years = sorted([int(str(v).strip()) for v in cleaned_eg])
                    metadata["start_date"] = f"{years[0]}-01-01T00:00:00"
                    metadata["end_date"] = f"{years[-1]}-12-31T00:00:00"
                elif not all_id_like:
                    metadata["categories"] = cleaned_eg

    # 6c. Numeric range parser — detect "Range: 1-100", "between 0 and 999", "values from 10 to 50"
    range_match = re.search(
        r'(?:range|between|from)\s*[:=\-\s]?\s*(\d+(?:\.\d+)?)\s*(?:to|-|and|–)\s*(\d+(?:\.\d+)?)',
        desc_clean,
        re.IGNORECASE
    )
    if range_match:
        try:
            r_min = float(range_match.group(1))
            r_max = float(range_match.group(2))
            if r_min == int(r_min):
                r_min = int(r_min)
            if r_max == int(r_max):
                r_max = int(r_max)
            metadata["range_min"] = r_min
            metadata["range_max"] = r_max
        except (ValueError, TypeError):
            pass

    # 6d. Date-ordering parser — detect "must be after Start_Date", ">= Admission_Date"
    date_after_match = re.search(
        r'(?:must\s+be\s+)?(?:after|>=|≥|later\s+than|greater\s+than(?:\s+or\s+equal\s+to)?)\s+([A-Za-z_]+(?:_[Dd]ate)?)',
        desc_clean,
        re.IGNORECASE
    )
    if date_after_match:
        ref_col = date_after_match.group(1).strip()
        if ref_col.lower() not in ['the', 'a', 'an', 'this', 'that']:
            metadata["date_after_column"] = ref_col

    # 6e. ID prefix pattern from examples — detect "e.g. P001, P002" to infer prefix + digit width
    if "pattern_value" not in metadata and "categories" not in metadata:
        id_eg_match = re.search(
            r'(?:e\.g\.?|eg\.?|format|pattern|like)\s*[,:]?\s*([A-Z]{1,6})(\d{2,6})',
            desc_clean,
            re.IGNORECASE
        )
        if id_eg_match:
            prefix = id_eg_match.group(1).upper()
            digit_width = len(id_eg_match.group(2))
            metadata["pattern_value"] = f"{prefix}{{seq:{digit_width}}}"
            try:
                metadata["seq_start"] = int(id_eg_match.group(2))
            except (ValueError, TypeError):
                metadata["seq_start"] = 1

    # 7. Length/Varchar limit detection
    len_match = re.search(
        r'(?:length|max\s+length|max_length|size|varchar|char)\s*(?:[:=\-\s]|\b)\s*\(?\s*(\d+)\s*\)?',
        desc_clean,
        re.IGNORECASE
    )
    if len_match:
        try:
            metadata["max_length"] = int(len_match.group(1).strip())
        except Exception:
            pass

    # 8. Formula / Calculated Columns Detection
    formula_match = re.search(
        r'(?:formula|calculated|equals|=)\s*[:\-\s]?\s*([^.\n]+)',
        desc_clean,
        re.IGNORECASE
    )
    if formula_match:
        expr = formula_match.group(1).strip()
        expr_clean = re.sub(r'^(as|is|to|be)\s+', '', expr, flags=re.IGNORECASE).strip()
        
        is_formula = False
        if desc_clean.count('=') < 2 and ',' not in expr_clean:
            has_other_op = any(op in expr_clean for op in ['+', '*', '/', '×']) or re.search(r'\b[x×]\b', expr_clean)
            has_subtraction = False
            if '-' in expr_clean:
                hyphens = re.findall(r'-', expr_clean)
                word_hyphens = re.findall(r'\b[a-zA-Z]+-[a-zA-Z]+\b', expr_clean)
                if len(hyphens) > len(word_hyphens):
                    has_subtraction = True
            if has_other_op or has_subtraction:
                is_formula = True
                
        if is_formula:
            expr_norm = expr_clean.replace('×', '*').replace(' x ', ' * ')
            metadata["formula"] = expr_norm
    else:
        # Fallback to direct operator matching for common expressions
        direct_formula = re.search(
            r'\b([a-zA-Z_][a-zA-Z0-9_\s]*)\s*([\+\-\*×/]|[\s]x[\s])\s*([a-zA-Z_][a-zA-Z0-9_\s]*)\b',
            desc_clean
        )
        if direct_formula:
            left_w = direct_formula.group(1).strip().lower()
            right_w = direct_formula.group(3).strip().lower()
            if not any(w in desc_clean.lower() for w in ["date", "dob", "format", "pattern", "join"]):
                expr_norm = direct_formula.group(0).replace('×', '*').replace(' x ', ' * ')
                metadata["formula"] = expr_norm

    # 8b. Date range parser
    date_range_match = re.search(
        r'(?:range|between|from)\s*[:=\-\s]?\s*(\d{4}[-/]\d{2}[-/]\d{2}|\d{4})\s*(?:to|-|and|–)\s*(\d{4}[-/]\d{2}[-/]\d{2}|\d{4})',
        desc_clean,
        re.IGNORECASE
    )
    if date_range_match:
        d1 = date_range_match.group(1).replace("/", "-").strip()
        d2 = date_range_match.group(2).replace("/", "-").strip()
        if len(d1) == 4 and d1.isdigit():
            d1 = f"{d1}-01-01T00:00:00"
        else:
            d1 = f"{d1}T00:00:00" if "T" not in d1 else d1
        if len(d2) == 4 and d2.isdigit():
            d2 = f"{d2}-12-31T00:00:00"
        else:
            d2 = f"{d2}T00:00:00" if "T" not in d2 else d2
        metadata["start_date"] = d1
        metadata["end_date"] = d2

    return metadata


def find_header_index(cols_lower: List[str], primary_patterns: List[str], fallback_patterns: List[str] = None, exclude_terms: List[str] = None) -> Optional[int]:
    if exclude_terms is None:
        exclude_terms = []
        
    # Phase 1: Try exact matches
    for pattern in primary_patterns:
        for idx, col in enumerate(cols_lower):
            if any(term in col for term in exclude_terms):
                continue
            if col == pattern:
                return idx
                
    # Phase 2: Try contains matches
    for pattern in primary_patterns:
        for idx, col in enumerate(cols_lower):
            if any(term in col for term in exclude_terms):
                continue
            if pattern in col:
                return idx

    # Phase 3: Try fallbacks if provided
    if fallback_patterns:
        for pattern in fallback_patterns:
            for idx, col in enumerate(cols_lower):
                if any(term in col for term in exclude_terms):
                    continue
                if col == pattern:
                    return idx
        for pattern in fallback_patterns:
            for idx, col in enumerate(cols_lower):
                if any(term in col for term in exclude_terms):
                    continue
                if pattern in col:
                    return idx
    return None


class ExcelParser(BaseParser):
    def parse(self, file_content: bytes, filename: str = "") -> dict:
        if not file_content:
            raise InvalidFileError("Uploaded Excel file is empty.")
        
        try:
            excel_file = pd.ExcelFile(io.BytesIO(file_content))
        except Exception as e:
            logger.error(f"Failed to parse Excel workbook: {e}")
            raise InvalidFileError(f"Corrupted or invalid Excel workbook: {str(e)}")

        sheet_names = excel_file.sheet_names

        # 1. Workbook Scanner (Step 1)
        valid_sheets = []
        ignored_sheets = []
        
        for name in sheet_names:
            try:
                # Load sheet to inspect
                df = excel_file.parse(name, nrows=500)
                if df.empty or len(df.columns) == 0:
                    ignored_sheets.append(name)
                    continue
                if df.dropna(how='all').empty:
                    ignored_sheets.append(name)
                    continue
                valid_sheets.append((name, df))
            except Exception:
                ignored_sheets.append(name)
                continue

        # Detect structures dynamically
        data_model_sheet = None
        relationships_sheet = None
        flat_spec_sheet = None
        
        for name, df in valid_sheets:
            try:
                cols_lower = [str(c).lower().strip() for c in df.columns]
                
                # Check for single-flat spec sheet: must have table/sheet AND column/field AND datatype/type
                has_table_col = find_header_index(cols_lower, ["table name", "table_name", "table", "sheet", "file"]) is not None
                has_column_col = find_header_index(
                    cols_lower, 
                    ["column name", "column_name", "field name", "field_name", "column", "field"],
                    ["name", "attribute"],
                    exclude_terms=["table", "sheet", "type", "key", "pk", "fk", "no", "num", "number", "seq", "index", "serial"]
                ) is not None
                has_type_col = find_header_index(
                    cols_lower,
                    ["datatype", "data type", "data_type", "type", "format"],
                    exclude_terms=["name", "column", "field", "table"]
                ) is not None
                
                if has_table_col and has_column_col and has_type_col:
                    flat_spec_sheet = name
                    break
            except Exception:
                continue

        if not flat_spec_sheet:
            # Detect DataModel sheet: describes tables, not columns.
            for name, df in valid_sheets:
                try:
                    cols_lower = [str(c).lower().strip() for c in df.columns]
                    # It must have table/sheet/file/entity columns
                    has_table_col = any(any(t in c for t in ["table", "file", "entity", "sheet"]) for c in cols_lower)
                    # It must NOT have column/field name columns (meaning it's table-level, not column-level)
                    has_column_col = any(any(col in c for col in ["column", "field"]) for c in cols_lower)
                    # Also check for table description/comment or category
                    has_meta_col = any(any(m in c for m in ["desc", "comment", "category", "rows", "count", "primary", "pk", "relation"]) for c in cols_lower)
                    
                    if has_table_col and not has_column_col and has_meta_col:
                        data_model_sheet = name
                        break
                except Exception:
                    continue

            # Detect Relationships sheet
            for name, df in valid_sheets:
                if name == data_model_sheet:
                    continue
                try:
                    cols_lower = [str(c).lower().strip() for c in df.columns]
                    # Must contain parent/primary table/column AND child/foreign table/column references
                    has_parent = any("parent" in c or "primary" in c or "source" in c or "pk" in c or "table1" in c or "table_1" in c for c in cols_lower)
                    has_child = any("child" in c or "foreign" in c or "target" in c or "fk" in c or "table2" in c or "table_2" in c for c in cols_lower)
                    if has_parent and has_child:
                        relationships_sheet = name
                        break
                except Exception:
                    continue

        # Classify remaining sheets
        table_sheets = []
        master_sheets = []
        if not flat_spec_sheet:
            for name, df in valid_sheets:
                if name in [data_model_sheet, relationships_sheet]:
                    continue
                try:
                    cols_lower = [str(c).lower().strip() for c in df.columns]
                    # It's a table definition sheet if it has column name AND datatype columns
                    has_column_col = find_header_index(
                        cols_lower, 
                        ["column name", "column_name", "field name", "field_name", "column", "field"],
                        ["name", "attribute"],
                        exclude_terms=["table", "sheet", "type", "key", "pk", "fk", "no", "num", "number", "seq", "index", "serial"]
                    ) is not None
                    has_type_col = find_header_index(
                        cols_lower,
                        ["datatype", "data type", "data_type", "type", "format"],
                        exclude_terms=["name", "column", "field", "table"]
                    ) is not None
                    
                    if has_column_col and has_type_col:
                        table_sheets.append(name)
                    else:
                        # Otherwise it contains actual data records (potential master/lookup data)
                        master_sheets.append(name)
                except Exception:
                    continue

        # Option A: Handle Multi-Sheet Data Dictionary
        is_data_dictionary = (data_model_sheet is not None) or (relationships_sheet is not None) or (len(table_sheets) > 0)
        if is_data_dictionary and (table_sheets or master_sheets):
            logger.info("Detected Excel file as a Multi-Sheet Data Dictionary.")
            
            # A.1. Parse DataModel / Tables sheet
            table_metadata = {}
            if data_model_sheet:
                try:
                    dm_df = excel_file.parse(data_model_sheet, nrows=500)
                    dm_cols = [str(c).lower().strip() for c in dm_df.columns]
                    
                    table_col_idx = find_header_index(dm_cols, ["table name", "table_name", "table", "sheet"], ["name", "entity"])
                    desc_col_idx = find_header_index(dm_cols, ["description", "desc", "definition", "comment"])
                    count_col_idx = find_header_index(dm_cols, ["count", "rows", "records", "row count", "record count", "expected rows"])
                    category_col_idx = find_header_index(dm_cols, ["category", "table type", "table_type", "classification", "type"])
                    pk_col_idx = find_header_index(dm_cols, ["primary key", "primary_key", "pk", "key"])
                    rel_col_idx = find_header_index(dm_cols, ["relationship", "relationships", "relation", "relations", "fk", "foreign key", "links"])
                    
                    if table_col_idx is not None:
                        for _, row in dm_df.iterrows():
                            t_name = str(row.iloc[table_col_idx]).strip()
                            if t_name and t_name.lower() != "nan":
                                t_desc = str(row.iloc[desc_col_idx]).strip() if desc_col_idx is not None and pd.notnull(row.iloc[desc_col_idx]) else None
                                t_category = str(row.iloc[category_col_idx]).strip() if category_col_idx is not None and pd.notnull(row.iloc[category_col_idx]) else None
                                t_pk = str(row.iloc[pk_col_idx]).strip() if pk_col_idx is not None and pd.notnull(row.iloc[pk_col_idx]) else None
                                t_rel = str(row.iloc[rel_col_idx]).strip() if rel_col_idx is not None and pd.notnull(row.iloc[rel_col_idx]) else None
                                t_count = 100
                                if count_col_idx is not None and pd.notnull(row.iloc[count_col_idx]):
                                    try:
                                        t_count = int(row.iloc[count_col_idx])
                                    except Exception:
                                        pass
                                table_metadata[t_name.lower()] = {
                                    "table_name": t_name,
                                    "description": t_desc,
                                    "category": t_category,
                                    "primary_key": t_pk,
                                    "relationship": t_rel,
                                    "row_count": t_count
                                }
                except Exception as e:
                    logger.warning(f"Failed to parse DataModel sheet: {e}")

            # A.2. Parse Relationships sheet
            relationships = []
            if relationships_sheet:
                try:
                    rel_df = excel_file.parse(relationships_sheet, nrows=500)
                    rel_cols = [str(c).lower().strip() for c in rel_df.columns]
                    
                    p_table_col = find_header_index(rel_cols, ["parent_table", "parent table", "primary_table", "primary table", "source_table", "source table", "pk_table", "pk table", "table1", "table_1"], ["parent", "source"])
                    p_col_col = find_header_index(rel_cols, ["parent_column", "parent column", "primary_key", "primary key", "source_column", "source column", "pk_column", "pk column", "pk", "column1", "column_1", "source_field", "source field"])
                    c_table_col = find_header_index(rel_cols, ["child_table", "child table", "foreign_table", "foreign table", "target_table", "target table", "fk_table", "fk table", "table2", "table_2"], ["child", "target"])
                    c_col_col = find_header_index(rel_cols, ["child_column", "child column", "foreign_key", "foreign key", "target_column", "target column", "fk_column", "fk column", "fk", "column2", "column_2", "target_field", "target field"])
                    card_col = find_header_index(rel_cols, ["cardinality", "relationship type", "relation_type", "type", "relation"])
                    
                    # Handle the specific Table-Relationship format in user uploads
                    if "file" in rel_cols and "primarykey" in rel_cols:
                        rows_list = []
                        file_idx = rel_cols.index("file")
                        pk_idx = rel_cols.index("primarykey")
                        rel_type_idx = rel_cols.index("relationship") if "relationship" in rel_cols else -1
                        for _, row in rel_df.iterrows():
                            f_val = str(row.iloc[file_idx]).strip()
                            pk_val = str(row.iloc[pk_idx]).strip()
                            rel_type = str(row.iloc[rel_type_idx]).strip().lower() if rel_type_idx != -1 else ""
                            rows_list.append((f_val, pk_val, rel_type))
                        
                        # Generic FK inference: for each pair of tables, check if one table's
                        # PK column name appears (with _ID suffix) as a potential FK in another.
                        # This works for ANY domain, not just retail/ecommerce.
                        table_pk_map = {}
                        for f_val, pk_val, rel_type in rows_list:
                            table_pk_map[f_val.lower()] = {
                                "original_name": f_val,
                                "pk": pk_val,
                                "rel_type": rel_type
                            }
                        
                        table_names = list(table_pk_map.keys())
                        for i, parent_name in enumerate(table_names):
                            parent_info = table_pk_map[parent_name]
                            parent_pk = parent_info["pk"]
                            for j, child_name in enumerate(table_names):
                                if i == j:
                                    continue
                                # Check if child table might reference parent via FK naming convention
                                # e.g., parent="stores" with PK="Stores_ID" -> child might have column "Stores_ID"
                                child_rel = table_pk_map[child_name].get("rel_type", "")
                                cardinality = "One-Many"
                                if child_rel in ["one-one", "1-1", "one_one", "1:1"]:
                                    cardinality = "One-One"
                                
                                relationships.append({
                                    "parent_table": parent_info["original_name"],
                                    "parent_field": parent_pk,
                                    "child_table": table_pk_map[child_name]["original_name"],
                                    "child_field": parent_pk,
                                    "cardinality": cardinality
                                })
                    elif None not in [p_table_col, p_col_col, c_table_col, c_col_col]:
                        for _, row in rel_df.iterrows():
                            p_t = str(row.iloc[p_table_col]).strip()
                            p_c = str(row.iloc[p_col_col]).strip()
                            c_t = str(row.iloc[c_table_col]).strip()
                            c_c = str(row.iloc[c_col_col]).strip()
                            card = str(row.iloc[card_col]).strip() if card_col is not None and pd.notnull(row.iloc[card_col]) else "One-Many"
                            
                            # Normalize cardinality values
                            card_lower = card.lower()
                            if "one to one" in card_lower or "1-1" in card_lower or "1:1" in card_lower or "one_one" in card_lower:
                                card = "One-One"
                            elif "many to one" in card_lower or "m-1" in card_lower or "m:1" in card_lower or "many_one" in card_lower:
                                card = "Many-One"
                            else:
                                card = "One-Many"
                                
                            if p_t and p_c and c_t and c_c and "nan" not in [p_t.lower(), p_c.lower(), c_t.lower(), c_c.lower()]:
                                relationships.append({
                                    "parent_table": p_t,
                                    "parent_field": p_c,
                                    "child_table": c_t,
                                    "child_field": c_c,
                                    "cardinality": card
                                })
                except Exception as e:
                    logger.warning(f"Failed to parse Relationships sheet: {e}")

            # A.2.5. Master Table Detection (Step 6)
            master_tables_set = set()
            
            # Any sheet classified as master_sheets (data sheet) is a master/lookup table
            for m_sheet in master_sheets:
                master_tables_set.add(m_sheet.lower().strip())
                
            # Check table metadata from DataModel sheet
            for t_name, t_meta in table_metadata.items():
                cat = str(t_meta.get("category", "")).lower()
                # If category explicitly says master/lookup/ref/static
                if any(k in cat for k in ["master", "lookup", "ref", "static", "code"]):
                    master_tables_set.add(t_name.lower().strip())
                # Or if row count is very low
                elif t_meta.get("row_count", 100) <= 50:
                    master_tables_set.add(t_name.lower().strip())
                    
            # Check relationship references: parent tables that have no foreign keys to other tables
            all_parents = {r["parent_table"].lower().strip() for r in relationships}
            all_children = {r["child_table"].lower().strip() for r in relationships}
            for parent in all_parents:
                if parent not in all_children:
                    t_meta = table_metadata.get(parent, {})
                    row_count = t_meta.get("row_count", 100)
                    if row_count <= 250:
                        master_tables_set.add(parent)

            # A.3. Parse individual table sheets
            sheets_data = []
            for sheet_name in table_sheets:
                try:
                    df = excel_file.parse(sheet_name, nrows=500)
                    cols_lower = [str(c).lower().strip() for c in df.columns]
                    
                    column_idx = find_header_index(
                        cols_lower,
                        primary_patterns=["column name", "column_name", "field name", "field_name", "column", "field"],
                        fallback_patterns=["name", "attribute"],
                        exclude_terms=["table", "sheet", "type", "key", "pk", "fk", "no", "num", "number", "seq", "index", "serial"]
                    )
                    type_idx = find_header_index(
                        cols_lower,
                        primary_patterns=["datatype", "data type", "data_type", "type", "format"],
                        exclude_terms=["name", "column", "field", "table"]
                    )
                    
                    if column_idx is None or type_idx is None:
                        logger.warning(f"Could not find required column name or type headers in sheet '{sheet_name}'")
                        continue
                        
                    column_col = df.columns[column_idx]
                    type_col = df.columns[type_idx]
                    
                    desc_idx = find_header_index(cols_lower, ["description", "desc", "definition", "comment", "comments"])
                    desc_col = df.columns[desc_idx] if desc_idx is not None else None
                    
                    null_idx = find_header_index(cols_lower, ["nullable", "null", "is_nullable", "is null"])
                    null_col = df.columns[null_idx] if null_idx is not None else None
                    
                    unique_idx = find_header_index(cols_lower, ["unique", "is_unique", "is unique"])
                    unique_col = df.columns[unique_idx] if unique_idx is not None else None
                    
                    pk_idx = find_header_index(cols_lower, ["primary key", "primary_key", "pk", "is_pk", "is pk", "key"], exclude_terms=["foreign", "fk", "parent", "ref"])
                    pk_col = df.columns[pk_idx] if pk_idx is not None else None
                    
                    fk_idx = find_header_index(cols_lower, ["foreign key", "foreign_key", "fk", "is_fk", "is fk", "parent_table", "parent table", "reference", "references"])
                    fk_col = df.columns[fk_idx] if fk_idx is not None else None
                    
                    len_idx = find_header_index(cols_lower, ["length", "max length", "max_length", "size", "precision"])
                    len_col = df.columns[len_idx] if len_idx is not None else None
                    
                    formula_idx = find_header_index(cols_lower, ["formula", "expression", "calculation", "calc_expr", "formula_expression", "calc"])
                    formula_col = df.columns[formula_idx] if formula_idx is not None else None

                    columns_data = []
                    for idx, row in df.iterrows():
                      try:
                        c_val = str(row[column_col]).strip() if pd.notnull(row[column_col]) else ""
                        c_val = normalize_column_name(c_val)
                        raw_type = str(row[type_col]).strip().lower() if pd.notnull(row[type_col]) else ""
                        
                        if not c_val or c_val.lower() == "nan" or not raw_type or raw_type.lower() == "nan":
                            continue
                            
                        # Normalize datatype using standard datatype normalizer
                        datatype = normalize_datatype(raw_type)
                            
                        # Dynamic type overrides for semantic correctness
                        c_val_lower = c_val.lower()
                        if any(k in c_val_lower for k in ["email", "name", "address", "phone", "mobile", "contact", "code", "method"]):
                            datatype = "string"
                            
                        description = str(row[desc_col]).strip() if desc_col and pd.notnull(row[desc_col]) else None
                        desc_meta = parse_description_metadata(description) if description else {}
                        
                        # Nullability
                        is_nullable = True
                        if null_col and pd.notnull(row[null_col]):
                            val_str = str(row[null_col]).lower().strip()
                            if val_str in ["no", "false", "f", "n", "0", "not nullable", "not null"]:
                                is_nullable = False
                        
                        # Uniqueness / PK
                        is_unique = desc_meta.get("unique", False)
                        if unique_col and pd.notnull(row[unique_col]):
                            val_str = str(row[unique_col]).lower().strip()
                            if val_str in ["yes", "true", "t", "y", "1", "unique"]:
                                is_unique = True
                                
                        if pk_col and pd.notnull(row[pk_col]):
                            val_str = str(row[pk_col]).lower().strip()
                            if val_str in ["yes", "true", "t", "y", "1", "pk", "primary", "primary key"]:
                                is_unique = True
                                is_nullable = False

                        # Length
                        max_len = desc_meta.get("max_length", 50)
                        if len_col and pd.notnull(row[len_col]):
                            try:
                                max_len = int(float(str(row[len_col]).strip()))
                            except Exception:
                                pass
                        
                        constraints = {
                            "nullable": is_nullable,
                            "unique": is_unique
                        }
                        
                        formula_val = str(row[formula_col]).strip() if formula_col and pd.notnull(row[formula_col]) else None
                        if formula_val and formula_val.lower() != "nan":
                            constraints["formula"] = formula_val
                            datatype = "calculated"
                        
                        if datatype == "integer":
                            constraints["min"] = 1
                            constraints["max"] = 100
                        elif datatype == "float":
                            constraints["min"] = 0.0
                            constraints["max"] = 100.0
                        elif datatype == "date":
                            constraints["start_date"] = "2020-01-01T00:00:00"
                            constraints["end_date"] = "2025-12-31T00:00:00"
                            if "date_format" in desc_meta:
                                constraints["date_format"] = desc_meta["date_format"]
                        elif datatype == "string":
                            constraints["min_length"] = 1
                            constraints["max_length"] = max_len

                        # Foreign Key / Parent relations
                        parent_table = desc_meta.get("parent_table")
                        parent_field = desc_meta.get("parent_field")
                        
                        # Override FK from explicitly defined FK columns if any
                        if fk_col and pd.notnull(row[fk_col]):
                            fk_val = str(row[fk_col]).strip()
                            if fk_val and fk_val.lower() not in ["no", "none", "false", "nan"]:
                                if "." in fk_val:
                                    parts = fk_val.split(".", 1)
                                    parent_table = parts[0].strip()
                                    parent_field = parts[1].strip()
                                elif "(" in fk_val and ")" in fk_val:
                                    parent_table = fk_val.split("(")[0].strip()
                                    parent_field = fk_val.split("(")[1].split(")")[0].strip()
                                else:
                                    parent_table = fk_val
                                    parent_field = c_val

                        # Fallback: cross reference with relationships sheet
                        if not parent_table or not parent_field:
                            for rel in relationships:
                                if rel["child_table"].lower() == sheet_name.lower() and rel["child_field"].lower() == c_val.lower():
                                    parent_table = rel["parent_table"]
                                    parent_field = rel["parent_field"]
                                    break
                                    
                        if parent_table:
                            constraints["parent_table"] = parent_table
                            constraints["parent_field"] = parent_field
                            if parent_table.lower().strip() in master_tables_set:
                                constraints["is_master_lookup"] = True
                                constraints["master_table"] = parent_table

                        # Categories from description regex
                        if "categories" in desc_meta:
                            if datatype not in ["date", "calculated"] and not any(x in c_val.lower() for x in ["date", "dob"]):
                                constraints["categories"] = desc_meta["categories"]
                                datatype = "category"
                            
                        # Formula from description regex
                        if "formula" in desc_meta:
                            constraints["formula"] = desc_meta["formula"]
                            datatype = "calculated"
                            
                        # Patterns from description regex
                        if "pattern_value" in desc_meta:
                            constraints["pattern_value"] = desc_meta["pattern_value"]
                            constraints["seq_start"] = desc_meta.get("seq_start", 1001)

                        # Numeric range overrides from description (e.g. "Range: 1-999")
                        if "range_min" in desc_meta:
                            constraints["min"] = desc_meta["range_min"]
                        if "range_max" in desc_meta:
                            constraints["max"] = desc_meta["range_max"]

                        # Date-ordering constraint from description (e.g. "must be after Start_Date")
                        if "date_after_column" in desc_meta:
                            constraints["date_after_column"] = desc_meta["date_after_column"]
                            
                        # Date range constraint from description
                        if "start_date" in desc_meta:
                            constraints["start_date"] = desc_meta["start_date"]
                        if "end_date" in desc_meta:
                            constraints["end_date"] = desc_meta["end_date"]
                            
                        # Infer semantic type
                        try:
                            if datatype == "integer":
                                dummy_series = pd.Series([1, 2, 3])
                            elif datatype == "float":
                                dummy_series = pd.Series([1.1, 2.2, 3.3])
                            elif datatype == "date":
                                dummy_series = pd.Series(["2020-01-01", "2021-01-01"])
                            elif datatype == "boolean":
                                dummy_series = pd.Series([True, False])
                            elif datatype == "category":
                                dummy_series = pd.Series(constraints.get("categories", ["val"]))
                            else:
                                name_words = c_val.lower().replace("_", " ").replace("-", " ").split()
                                if is_unique and any(w in ["id", "code", "no", "num"] for w in name_words):
                                    prefix = get_clean_id_prefix(c_val, sheet_name)
                                    dummy_series = pd.Series([f"{prefix}0001", f"{prefix}0002", f"{prefix}0003"])
                                else:
                                    dummy_series = pd.Series(["value1", "value2"])
                                    
                            inferred = infer_field_type(dummy_series, c_val)
                            semantic_type = inferred.get("semantic_type", inferred.get("type", "string"))
                            generator_hint = inferred.get("faker_type", inferred.get("type", "string"))
                            
                            if inferred.get("type") == "category" and "categories" not in constraints:
                                vals = inferred.get("values", [])
                                if not (vals and all(isinstance(v, str) and (v.lower() in ["value1", "value2"] or re.match(r'^value\d+$', v.lower())) for v in vals)):
                                    constraints["categories"] = vals
                            if inferred.get("type") == "pattern" and "pattern_value" not in constraints:
                                constraints["pattern_value"] = inferred.get("pattern_value")
                                constraints["seq_start"] = inferred.get("seq_start")
                        except Exception as infer_err:
                            logger.warning(f"Semantic inference failed for column '{c_val}' in sheet '{sheet_name}': {infer_err}")
                            semantic_type = datatype
                            generator_hint = datatype

                        # Improve semantic classification (Step 7) using all metadata context
                        desc_lower = description.lower() if description else ""
                        
                        if "categories" in constraints:
                            semantic_type = "category"
                            generator_hint = "category_generator"
                        elif "pattern_value" in constraints:
                            semantic_type = "pattern"
                            generator_hint = "pattern_generator"
                        elif constraints.get("is_master_lookup"):
                            semantic_type = "pattern"
                            generator_hint = "pattern_generator"
                        elif datatype == "date" or "date_format" in constraints:
                            semantic_type = "date"
                            generator_hint = "date_generator"
                        elif datatype == "boolean":
                            semantic_type = "active"
                            generator_hint = "boolean_generator"
                        else:
                            # Contextual description matching
                            if any(w in desc_lower for w in ["first name", "given name"]):
                                semantic_type = "first_name"
                                generator_hint = "first_name_generator"
                            elif any(w in desc_lower for w in ["last name", "surname"]):
                                semantic_type = "last_name"
                                generator_hint = "last_name_generator"
                            elif any(w in desc_lower for w in ["full name", "patient name", "employee name"]):
                                semantic_type = "full_name"
                                generator_hint = "name_generator"
                            elif any(w in desc_lower for w in ["email"]):
                                semantic_type = "email"
                                generator_hint = "email_generator"
                            elif any(w in desc_lower for w in ["phone", "mobile", "telephone"]):
                                semantic_type = "phone"
                                generator_hint = "phone_generator"
                            elif any(w in desc_lower for w in ["salary", "income", "amount", "price", "charge", "cost"]):
                                semantic_type = "amount"
                                generator_hint = "currency_generator"
                            elif any(w in desc_lower for w in ["gender", "sex"]):
                                semantic_type = "gender"
                                generator_hint = "category_generator"
                            elif any(w in desc_lower for w in ["status"]):
                                semantic_type = "status"
                                generator_hint = "category_generator"


                        # If we explicitly parsed category or pattern, override semantic/generator hints
                        if "categories" in constraints:
                            semantic_type = "category"
                        elif "pattern_value" in constraints:
                            semantic_type = "pattern"

                        columns_data.append({
                            "name": c_val,
                            "datatype": datatype,
                            "order": len(columns_data),
                            "sample_values": [],
                            "description": description,
                            "constraints": constraints,
                            "semantic_type": semantic_type,
                            "generator_hint": generator_hint
                        })
                      except Exception as col_err:
                        logger.warning(f"Error parsing column at row {idx} in sheet '{sheet_name}': {col_err}")
                        continue

                    t_meta = table_metadata.get(sheet_name.lower(), {})
                    sheets_data.append({
                        "sheet_name": sheet_name,
                        "is_empty": len(columns_data) == 0,
                        "row_count": t_meta.get("row_count", 100),
                        "columns": columns_data
                    })
                except Exception as e:
                    import traceback
                    logger.warning(f"Failed to parse individual sheet '{sheet_name}': {e}\n{traceback.format_exc()}")
                    sheets_data.append({
                        "sheet_name": sheet_name,
                        "is_empty": True,
                        "columns": []
                    })
                    
            # Parse Master Tables actual data (lookup records) (Step 10)
            master_data = {}
            for m_sheet in master_sheets:
                try:
                    m_df = excel_file.parse(m_sheet, nrows=500)
                    if not m_df.empty:
                        rows = m_df.dropna(how='all').astype(object).where(pd.notnull(m_df), None).to_dict(orient='records')
                        clean_rows = []
                        for r in rows:
                            clean_rows.append({str(k).lower().strip(): v for k, v in r.items()})
                        master_data[m_sheet.lower()] = {
                            "sheet_name": m_sheet,
                            "columns": list(m_df.columns),
                            "data": clean_rows
                        }
                except Exception as e:
                    logger.warning(f"Failed to parse master data sheet '{m_sheet}': {e}")

            return {
                "filename": filename,
                "file_type": "excel_specification",
                "workbook_structure": {
                    "data_model_sheet": data_model_sheet,
                    "relationships_sheet": relationships_sheet,
                    "table_definition_sheets": table_sheets,
                    "master_table_sheets": master_sheets,
                    "ignored_sheets": ignored_sheets
                },
                "table_metadata": table_metadata,
                "relationships": relationships,
                "master_data": master_data,
                "sheets": sheets_data
            }

        # Option B: Legay flat specification sheet
        if flat_spec_sheet is not None:
            spec_df = excel_file.parse(flat_spec_sheet, nrows=500)
            logger.info("Detected Excel file as a Schema Specification / Data Dictionary.")
            cols_lower = [str(c).lower().strip() for c in spec_df.columns]
            
            # Resolve actual column headers using find_header_index helper
            table_col_idx = find_header_index(cols_lower, ["table name", "table_name", "table", "sheet"])
            column_col_idx = find_header_index(
                cols_lower,
                primary_patterns=["column name", "column_name", "field name", "field_name", "column", "field"],
                fallback_patterns=["name", "attribute"],
                exclude_terms=["table", "sheet", "type", "key", "pk", "fk", "no", "num", "number", "seq", "index", "serial"]
            )
            type_col_idx = find_header_index(
                cols_lower,
                primary_patterns=["datatype", "data type", "data_type", "type", "format"],
                exclude_terms=["name", "column", "field", "table"]
            )
            
            if table_col_idx is None or column_col_idx is None or type_col_idx is None:
                raise InvalidFileError("Required columns (Table, Column/Field Name, Datatype/Type) not found in Excel specification sheet.")
                
            table_col = spec_df.columns[table_col_idx]
            column_col = spec_df.columns[column_col_idx]
            type_col = spec_df.columns[type_col_idx]
            
            desc_idx = find_header_index(cols_lower, ["description", "desc", "definition", "comment", "comments"])
            desc_col = spec_df.columns[desc_idx] if desc_idx is not None else None
            
            null_idx = find_header_index(cols_lower, ["nullable", "null", "is_nullable", "is null"])
            null_col = spec_df.columns[null_idx] if null_idx is not None else None
            
            unique_idx = find_header_index(cols_lower, ["unique", "is_unique", "is unique"])
            unique_col = spec_df.columns[unique_idx] if unique_idx is not None else None
            
            pk_idx = find_header_index(cols_lower, ["primary key", "primary_key", "pk", "is_pk", "is pk", "key"], exclude_terms=["foreign", "fk", "parent", "ref"])
            pk_col = spec_df.columns[pk_idx] if pk_idx is not None else None
            
            fk_idx = find_header_index(cols_lower, ["foreign key", "foreign_key", "fk", "is_fk", "is fk", "parent_table", "parent table", "reference", "references"])
            fk_col = spec_df.columns[fk_idx] if fk_idx is not None else None
            
            count_idx = find_header_index(cols_lower, ["count", "record", "rows", "expected rows"])
            count_col = spec_df.columns[count_idx] if count_idx is not None else None

            tables_map = {}
            for _, row in spec_df.iterrows():
                t_val = str(row[table_col]).strip() if pd.notnull(row[table_col]) else ""
                c_val = str(row[column_col]).strip() if pd.notnull(row[column_col]) else ""
                c_val = normalize_column_name(c_val)
                raw_type = str(row[type_col]).strip().lower() if pd.notnull(row[type_col]) else ""
                
                if not t_val or t_val.lower() == "nan" or not c_val or c_val.lower() == "nan":
                    continue
                    
                if t_val not in tables_map:
                    tables_map[t_val] = {
                        "sheet_name": t_val,
                        "row_count": 100,
                        "columns": []
                    }
                    
                if count_col and pd.notnull(row[count_col]):
                    try:
                        tables_map[t_val]["row_count"] = int(row[count_col])
                    except Exception:
                        pass
                
                # Normalize datatype using standard datatype normalizer
                datatype = normalize_datatype(raw_type)
                    
                description = str(row[desc_col]).strip() if desc_col and pd.notnull(row[desc_col]) else None
                
                is_nullable = True
                if null_col and pd.notnull(row[null_col]):
                    val_str = str(row[null_col]).lower().strip()
                    if val_str in ["no", "false", "f", "n", "0", "not nullable", "not null"]:
                        is_nullable = False
                        
                is_unique = False
                if unique_col and pd.notnull(row[unique_col]):
                    val_str = str(row[unique_col]).lower().strip()
                    if val_str in ["yes", "true", "t", "y", "1", "unique"]:
                        is_unique = True
                        
                if pk_col and pd.notnull(row[pk_col]):
                    val_str = str(row[pk_col]).lower().strip()
                    if val_str in ["yes", "true", "t", "y", "1", "pk", "primary", "primary key"]:
                        is_unique = True
                        is_nullable = False

                constraints = {
                    "nullable": is_nullable,
                    "unique": is_unique
                }
                if datatype == "integer":
                    constraints["min"] = 1
                    constraints["max"] = 100
                elif datatype == "float":
                    constraints["min"] = 0.0
                    constraints["max"] = 100.0
                elif datatype == "date":
                    constraints["start_date"] = "2020-01-01T00:00:00"
                    constraints["end_date"] = "2025-12-31T00:00:00"
                elif datatype == "string":
                    constraints["min_length"] = 1
                    constraints["max_length"] = 50
                    
                parent_table = None
                parent_field = None
                if fk_col and pd.notnull(row[fk_col]):
                    fk_val = str(row[fk_col]).strip()
                    if fk_val and fk_val.lower() not in ["no", "none", "false", "nan"]:
                        if "." in fk_val:
                            parts = fk_val.split(".", 1)
                            parent_table = parts[0].strip()
                            parent_field = parts[1].strip()
                        elif "(" in fk_val and ")" in fk_val:
                            parent_table = fk_val.split("(")[0].strip()
                            parent_field = fk_val.split("(")[1].split(")")[0].strip()
                        else:
                            parent_table = fk_val
                            parent_field = c_val
                            
                if parent_table:
                    constraints["parent_table"] = parent_table
                    constraints["parent_field"] = parent_field

                # Parse description metadata for categories, ranges, dates, patterns
                desc_meta = parse_description_metadata(description) if description else {}
                
                is_date_field = (datatype == "date" or any(x in c_val.lower() for x in ["date", "dob"]))
                if "categories" in desc_meta and not is_date_field:
                    constraints["categories"] = desc_meta["categories"]
                    datatype = "category"
                if "pattern_value" in desc_meta:
                    constraints["pattern_value"] = desc_meta["pattern_value"]
                    constraints["seq_start"] = desc_meta.get("seq_start", 1001)
                if "range_min" in desc_meta:
                    constraints["min"] = desc_meta["range_min"]
                if "range_max" in desc_meta:
                    constraints["max"] = desc_meta["range_max"]
                if "date_after_column" in desc_meta:
                    constraints["date_after_column"] = desc_meta["date_after_column"]
                if "unique" in desc_meta:
                    constraints["unique"] = True
                    is_unique = True
                if "date_format" in desc_meta:
                    constraints["date_format"] = desc_meta["date_format"]
                if "start_date" in desc_meta:
                    constraints["start_date"] = desc_meta["start_date"]
                if "end_date" in desc_meta:
                    constraints["end_date"] = desc_meta["end_date"]
                if not parent_table and "parent_table" in desc_meta:
                    constraints["parent_table"] = desc_meta["parent_table"]
                    if "parent_field" in desc_meta:
                        constraints["parent_field"] = desc_meta["parent_field"]

                # Infer semantic type
                if datatype == "integer":
                    dummy_series = pd.Series([1, 2, 3])
                elif datatype == "float":
                    dummy_series = pd.Series([1.1, 2.2, 3.3])
                elif datatype == "date":
                    dummy_series = pd.Series(["2020-01-01", "2021-01-01"])
                elif datatype == "boolean":
                    dummy_series = pd.Series([True, False])
                else:
                    name_words = c_val.lower().replace("_", " ").replace("-", " ").split()
                    if is_unique and any(w in ["id", "code", "no", "num"] for w in name_words):
                        prefix = get_clean_id_prefix(c_val, t_val)
                        dummy_series = pd.Series([f"{prefix}0001", f"{prefix}0002", f"{prefix}0003"])
                    else:
                        dummy_series = pd.Series(["value1", "value2"])
                        
                inferred = infer_field_type(dummy_series, c_val)
                semantic_type = inferred.get("semantic_type", inferred.get("type", "string"))
                if inferred.get("type") == "category":
                    vals = inferred.get("values", [])
                    if not (vals and all(isinstance(v, str) and (v.lower() in ["value1", "value2"] or re.match(r'^value\d+$', v.lower())) for v in vals)):
                        constraints["categories"] = vals
                if inferred.get("type") == "pattern":
                    constraints["pattern_value"] = inferred.get("pattern_value")
                    constraints["seq_start"] = inferred.get("seq_start")
                
                tables_map[t_val]["columns"].append({
                    "name": c_val,
                    "datatype": datatype,
                    "order": len(tables_map[t_val]["columns"]),
                    "sample_values": [],
                    "description": description,
                    "constraints": constraints,
                    "semantic_type": semantic_type,
                    "generator_hint": inferred.get("faker_type", inferred.get("type", "string"))
                })
                
            sheets_data = []
            for t_name, t_meta in tables_map.items():
                sheets_data.append({
                    "sheet_name": t_name,
                    "is_empty": len(t_meta["columns"]) == 0,
                    "row_count": t_meta["row_count"],
                    "columns": t_meta["columns"]
                })
                
            return {
                "filename": filename,
                "file_type": "excel_specification",
                "sheets": sheets_data
            }

        # Otherwise, parse sheets as raw sample tables
        sheets_data = []
        for sheet_name in excel_file.sheet_names:
            try:
                df = excel_file.parse(sheet_name)
            except Exception as e:
                logger.warning(f"Failed to parse sheet '{sheet_name}' in workbook '{filename}': {e}")
                sheets_data.append({
                    "sheet_name": sheet_name,
                    "is_empty": True,
                    "columns": []
                })
                continue

            is_empty = df.empty or len(df.columns) == 0
            columns_data = []
            
            if not is_empty:
                for idx, col_name in enumerate(df.columns):
                    try:
                        col_meta = extract_column_metadata(df[col_name], idx)
                        columns_data.append(col_meta)
                    except Exception as e:
                        logger.error(f"Error parsing column {col_name} in sheet {sheet_name}: {e}")
                        columns_data.append({
                            "name": str(col_name),
                            "datatype": "string",
                            "order": idx,
                            "sample_values": [],
                            "description": None,
                            "constraints": {"nullable": True, "unique": False}
                        })
            
            sheets_data.append({
                "sheet_name": sheet_name,
                "is_empty": is_empty,
                "columns": columns_data
            })

        return {
            "filename": filename,
            "file_type": "excel",
            "sheets": sheets_data
        }


class CSVParser(BaseParser):
    def parse(self, file_content: bytes, filename: str = "") -> dict:
        if not file_content:
            raise InvalidFileError("Uploaded CSV file is empty.")
            
        try:
            try:
                df = pd.read_csv(io.StringIO(file_content.decode("utf-8")))
            except UnicodeDecodeError:
                df = pd.read_csv(io.StringIO(file_content.decode("latin-1")))
        except Exception as e:
            logger.error(f"Failed to parse CSV file: {e}")
            raise InvalidFileError(f"Invalid or corrupted CSV file: {str(e)}")

        is_empty = df.empty or len(df.columns) == 0
        columns_data = []
        sheet_name = filename.rsplit(".", 1)[0] if filename else "csv_data"
        
        if not is_empty:
            for idx, col_name in enumerate(df.columns):
                try:
                    col_meta = extract_column_metadata(df[col_name], idx)
                    columns_data.append(col_meta)
                except Exception as e:
                    logger.error(f"Error parsing column {col_name} in CSV: {e}")
                    columns_data.append({
                        "name": str(col_name),
                        "datatype": "string",
                        "order": idx,
                        "sample_values": [],
                        "description": None,
                        "constraints": {"nullable": True, "unique": False}
                    })

        return {
            "filename": filename,
            "file_type": "csv",
            "sheets": [{
                "sheet_name": sheet_name,
                "is_empty": is_empty,
                "columns": columns_data
            }]
        }


class JSONParser(BaseParser):
    def parse(self, file_content: bytes, filename: str = "") -> dict:
        if not file_content:
            raise InvalidFileError("Uploaded JSON file is empty.")
            
        try:
            data = json.loads(file_content.decode("utf-8"))
        except Exception as e:
            logger.error(f"Failed to decode JSON: {e}")
            raise InvalidFileError(f"Invalid or corrupted JSON file: {str(e)}")

        sheets_data = []
        
        # Case 1: Dict representing multiple sheets: {"TableA": [rows], "TableB": [rows]}
        if isinstance(data, dict) and all(isinstance(v, list) for v in data.values()):
            for table_name, rows in data.items():
                if not rows:
                    sheets_data.append({
                        "sheet_name": table_name,
                        "is_empty": True,
                        "columns": []
                    })
                    continue
                try:
                    df = pd.DataFrame(rows)
                    is_empty = df.empty or len(df.columns) == 0
                    columns_data = []
                    if not is_empty:
                        for idx, col_name in enumerate(df.columns):
                            columns_data.append(extract_column_metadata(df[col_name], idx))
                    sheets_data.append({
                        "sheet_name": table_name,
                        "is_empty": is_empty,
                        "columns": columns_data
                    })
                except Exception as e:
                    logger.warning(f"Failed to parse nested JSON table '{table_name}': {e}")
                    sheets_data.append({
                        "sheet_name": table_name,
                        "is_empty": True,
                        "columns": []
                    })
                    
        # Case 2: List of dictionaries (single table)
        elif isinstance(data, list):
            sheet_name = filename.rsplit(".", 1)[0] if filename else "json_data"
            if not data:
                sheets_data.append({
                    "sheet_name": sheet_name,
                    "is_empty": True,
                    "columns": []
                })
            else:
                try:
                    df = pd.DataFrame(data)
                    is_empty = df.empty or len(df.columns) == 0
                    columns_data = []
                    if not is_empty:
                        for idx, col_name in enumerate(df.columns):
                            columns_data.append(extract_column_metadata(df[col_name], idx))
                    sheets_data.append({
                        "sheet_name": sheet_name,
                        "is_empty": is_empty,
                        "columns": columns_data
                    })
                except Exception as e:
                    logger.error(f"Failed to parse JSON list to DataFrame: {e}")
                    raise InvalidFileError(f"Failed to parse JSON records structure: {str(e)}")
                    
        # Case 3: Dict of lists (single table, e.g. {"colA": [1, 2], "colB": [3, 4]})
        elif isinstance(data, dict) and all(isinstance(v, list) and not isinstance(v, dict) for v in data.values()):
            sheet_name = filename.rsplit(".", 1)[0] if filename else "json_data"
            try:
                df = pd.DataFrame(data)
                is_empty = df.empty or len(df.columns) == 0
                columns_data = []
                if not is_empty:
                    for idx, col_name in enumerate(df.columns):
                        columns_data.append(extract_column_metadata(df[col_name], idx))
                sheets_data.append({
                    "sheet_name": sheet_name,
                    "is_empty": is_empty,
                    "columns": columns_data
                })
            except Exception as e:
                logger.error(f"Failed to parse JSON columns: {e}")
                raise InvalidFileError(f"Failed to parse JSON columns structure: {str(e)}")
                
        # Fallback case: single dictionary record
        else:
            sheet_name = filename.rsplit(".", 1)[0] if filename else "json_data"
            try:
                df = pd.DataFrame([data] if isinstance(data, dict) else data)
                is_empty = df.empty or len(df.columns) == 0
                columns_data = []
                if not is_empty:
                    for idx, col_name in enumerate(df.columns):
                        columns_data.append(extract_column_metadata(df[col_name], idx))
                sheets_data.append({
                    "sheet_name": sheet_name,
                    "is_empty": is_empty,
                    "columns": columns_data
                })
            except Exception as e:
                logger.error(f"Unsupported JSON layout or parsing failed: {e}")
                raise InvalidFileError(f"Unsupported JSON schema layout: {str(e)}")

        return {
            "filename": filename,
            "file_type": "json",
            "sheets": sheets_data
        }


class PDFParser(BaseParser):
    def parse(self, file_content: bytes, filename: str = "") -> dict:
        if not file_content:
            raise InvalidFileError("Uploaded PDF file is empty.")
            
        try:
            reader = pypdf.PdfReader(io.BytesIO(file_content))
        except Exception as e:
            logger.error(f"Failed to read PDF document: {e}")
            raise InvalidFileError(f"Invalid or corrupted PDF file: {str(e)}")

        sheets_data = []
        table_count = 0
        
        for page_idx, page in enumerate(reader.pages):
            try:
                text = page.extract_text()
            except Exception as e:
                logger.warning(f"Failed to extract text from PDF page {page_idx}: {e}")
                continue
                
            if not text or not text.strip():
                continue
                
            tables = extract_tables_from_pdf_text(text)
            for df in tables:
                table_count += 1
                is_empty = df.empty or len(df.columns) == 0
                columns_data = []
                
                if not is_empty:
                    for idx, col_name in enumerate(df.columns):
                        try:
                            col_meta = extract_column_metadata(df[col_name], idx)
                            columns_data.append(col_meta)
                        except Exception as e:
                            logger.error(f"Error parsing column '{col_name}' from PDF table: {e}")
                            columns_data.append({
                                "name": str(col_name),
                                "datatype": "string",
                                "order": idx,
                                "sample_values": [],
                                "description": None,
                                "constraints": {"nullable": True, "unique": False}
                            })
                            
                sheets_data.append({
                    "sheet_name": f"Page_{page_idx+1}_Table_{table_count}",
                    "is_empty": is_empty,
                    "columns": columns_data
                })
                
        # If no tables were detected, return an empty sheet with base file name
        if not sheets_data:
            sheet_name = filename.rsplit(".", 1)[0] if filename else "pdf_data"
            sheets_data.append({
                "sheet_name": sheet_name,
                "is_empty": True,
                "columns": []
            })
            
        return {
            "filename": filename,
            "file_type": "pdf",
            "sheets": sheets_data
        }


class ParserFactory:
    @staticmethod
    def get_parser(filename: str) -> BaseParser:
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext in ("xlsx", "xls"):
            return ExcelParser()
        elif ext == "csv":
            return CSVParser()
        elif ext == "json":
            return JSONParser()
        elif ext == "pdf":
            return PDFParser()
        else:
            raise UnsupportedFormatError(f"Unsupported file format: '.{ext}'")


# --- Schema Manager ---

class SchemaManager:
    def __init__(self, storage_dir: Optional[str] = None):
        if storage_dir is None:
            # Default storage folder under dynamic/schemas
            current_dir = os.path.dirname(os.path.abspath(__file__))
            self.storage_dir = os.path.join(current_dir, "schemas")
        else:
            self.storage_dir = storage_dir
            
        os.makedirs(self.storage_dir, exist_ok=True)
        self._cache: Dict[str, dict] = {}
        self._load_all_from_disk()

    def _load_all_from_disk(self):
        try:
            for filename in os.listdir(self.storage_dir):
                if filename.endswith(".json"):
                    schema_id = filename.rsplit(".", 1)[0]
                    file_path = os.path.join(self.storage_dir, filename)
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            self._cache[schema_id] = json.load(f)
                    except Exception as e:
                        logger.warning(f"Failed to load schema {filename} from disk: {e}")
        except Exception as e:
            logger.error(f"Error accessing schema storage directory: {e}")

    def save_schema(self, schema: dict, schema_id: Optional[str] = None) -> str:
        if schema_id is None:
            schema_id = str(uuid.uuid4())
            
        schema["schema_id"] = schema_id
        self._cache[schema_id] = schema
        
        file_path = os.path.join(self.storage_dir, f"{schema_id}.json")
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(schema, f, indent=4, ensure_ascii=False)
            logger.info(f"Successfully saved schema ID {schema_id} to disk.")
        except Exception as e:
            logger.error(f"Failed to save schema {schema_id} to disk: {e}")
            raise InvalidFileError(f"Failed to persist schema on disk: {str(e)}")
            
        return schema_id

    def get_schema(self, schema_id: str) -> Optional[dict]:
        return self._cache.get(schema_id)

    def list_schemas(self) -> List[dict]:
        return [
            {
                "schema_id": sid,
                "filename": schema.get("filename", "unknown"),
                "file_type": schema.get("file_type", "unknown"),
                "sheet_count": len(schema.get("sheets", []))
            }
            for sid, schema in self._cache.items()
        ]
        
    def delete_schema(self, schema_id: str) -> bool:
        if schema_id in self._cache:
            del self._cache[schema_id]
            file_path = os.path.join(self.storage_dir, f"{schema_id}.json")
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    logger.info(f"Deleted schema file {file_path}")
                except Exception as e:
                    logger.error(f"Failed to delete schema file {file_path}: {e}")
            return True
        return False