import os
import json
import uuid
import logging
import random
import re
import string
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from faker import Faker
from simpleeval import simple_eval
from dynamic.schema_reader import normalize_pattern_template

def get_clean_id_prefix(col_name: str) -> str:
    # Clean up name: remove underscores, hyphens, and the suffix '_id' or 'id'
    clean = re.sub(r'(_id|id|_code|code)$', '', col_name, flags=re.IGNORECASE).strip()
    clean = re.sub(r'[^a-zA-Z]', '', clean) # Keep only alphabetic letters
    if len(clean) >= 3:
        return clean[:3].upper()
    
    # Fallback to original col name
    orig_clean = re.sub(r'[^a-zA-Z]', '', col_name)
    if orig_clean.lower() == "id":
        return "IDX"
    if len(orig_clean) >= 3:
        return orig_clean[:3].upper()
    return (orig_clean + "XXX")[:3].upper()

# Setup local logger
logger = logging.getLogger("synthetic_data_generator")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

fake = Faker()
fake_in = Faker(['en_IN'])

class SyntheticDataGenerator:
    def generate_value(self, col_name: str, rules: Dict[str, Any]) -> Any:
        semantic_type = rules.get("semantic_type", "TEXT")
        col_clean = str(col_name).lower().strip()
        
        # 1. Enforce parsed Enums strictly (e.g., M/F, I/O, 1/2/3)
        if rules.get("is_enum") and rules.get("allowed_values"):
            return random.choice(rules["allowed_values"])

        # 2. Strict Cpt/Icd/Npi Domain Code Generators (Bypass random string fallback)
        if semantic_type == "SYSTEM_CODE" or "code" in col_clean or "npi" in col_clean or "drg" in col_clean:
            if "npi" in col_clean:
                return "".join(random.choices(string.digits, k=10)) # Real NPI Code configuration
            elif "zip" in col_clean:
                return fake_in.postcode()
            # Dynamic short database code strings mimic
            return "".join(random.choices(string.ascii_uppercase + string.digits, k=5))

        # 3. Code Patterns
        if semantic_type == "CODE_PATTERN" or rules.get("pattern"):
            tgt_pattern = rules.get("pattern", "ABC-XXXXX")
            prefix = tgt_pattern.split('-')[0]
            suffix = tgt_pattern.split('-')[1] if '-' in tgt_pattern else tgt_pattern
            x_count = suffix.count('X')
            digits = "".join(random.choices(string.digits, k=x_count))
            return f"{prefix}-{digits}"

        # 4. Core Realistic Providers Mapping
        if semantic_type == "PERSON_NAME" or "name" in col_clean:
            return fake_in.name()
        elif semantic_type == "EMAIL" or "email" in col_clean:
            return fake_in.ascii_company_email()
        elif semantic_type == "PHONE" or "phone" in col_clean:
            return fake_in.msisdn()[-10:]
        elif semantic_type == "DATE" or "date" in col_clean:
            return str(fake_in.date_between(start_date='-4y', end_date='today'))
        elif semantic_type == "AMOUNT":
            return round(random.uniform(100.0, 50000.0), 2)
        elif semantic_type == "INTEGER":
            if "id" in col_clean:
                return random.randint(10000, 99999)
            return random.randint(1, 100)
            
        return fake_in.sentence(nb_words=4)

# ============================================================
# DATASET MANAGER — Persistence Layer
# ============================================================

class DatasetManager:
    """
    Manages saving, loading, listing, and deleting of generated datasets.
    """
    def __init__(self, storage_dir: Optional[str] = None):
        if storage_dir is None:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            self.storage_dir = os.path.join(current_dir, "generated_datasets")
        else:
            self.storage_dir = storage_dir

        os.makedirs(self.storage_dir, exist_ok=True)
        self._cache: Dict[str, dict] = {}
        self._load_all_from_disk()

    def _load_all_from_disk(self):
        """Loads all dataset JSON files from disk into memory cache."""
        try:
            for filename in os.listdir(self.storage_dir):
                if filename.endswith(".json"):
                    dataset_id = filename.rsplit(".", 1)[0]
                    file_path = os.path.join(self.storage_dir, filename)
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            self._cache[dataset_id] = json.load(f)
                    except Exception as e:
                        logger.warning(f"Failed to load dataset {filename}: {e}")
        except Exception as e:
            logger.error(f"Error accessing dataset directory: {e}")

    def save_dataset(self, dataset: dict, dataset_id: Optional[str] = None) -> str:
        """Saves a dataset to disk and cache."""
        if dataset_id is None:
            dataset_id = str(uuid.uuid4())

        dataset["dataset_id"] = dataset_id
        self._cache[dataset_id] = dataset

        file_path = os.path.join(self.storage_dir, f"{dataset_id}.json")
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(dataset, f, indent=4, ensure_ascii=False, default=str)
            logger.info(f"Successfully saved dataset ID {dataset_id} to disk.")
        except Exception as e:
            logger.error(f"Failed to save dataset {dataset_id}: {e}")
            raise RuntimeError(f"Failed to persist dataset: {str(e)}")

        return dataset_id

    def get_dataset(self, dataset_id: str) -> Optional[dict]:
        """Retrieves a dataset by its ID."""
        return self._cache.get(dataset_id)

    def list_datasets(self) -> List[dict]:
        """Lists metadata for all stored datasets."""
        return [
            {
                "dataset_id": did,
                "source_blueprint_id": ds.get("source_blueprint_id", None),
                "filename": ds.get("filename", "unknown"),
                "sheet_count": len(ds.get("dataset", {})) if isinstance(ds.get("dataset"), dict) else 0,
                "metadata": ds.get("metadata", {})
            }
            for did, ds in self._cache.items()
        ]

    def delete_dataset(self, dataset_id: str) -> bool:
        """Deletes a dataset from cache and disk."""
        if dataset_id in self._cache:
            del self._cache[dataset_id]
            file_path = os.path.join(self.storage_dir, f"{dataset_id}.json")
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    logger.info(f"Deleted dataset file {file_path}")
                except Exception as e:
                    logger.error(f"Failed to delete dataset file {file_path}: {e}")
            return True
        return False


# ============================================================
# COLUMN VALUE GENERATION HELPERS
# ============================================================

def generate_column_value(col: dict, row_so_far: dict, seq_num: int, parent_temp_id: Optional[str] = None, generated_pks: Optional[dict] = None) -> any:
    """Generates value for a specific blueprint column configuration."""
    constraints = col.get("constraints", {}) or {}
    
    # 1. Calculated (Formula)
    formula = constraints.get("formula") or col.get("formula")
    if formula:
        try:
            eval_names = {}
            for k, v in row_so_far.items():
                eval_names[k] = v
                eval_names[k.lower()] = v
                eval_names[k.upper()] = v
                eval_names[k.replace(" ", "_")] = v
                eval_names[k.replace(" ", "_").lower()] = v
                eval_names[k.replace(" ", "_").upper()] = v
            return simple_eval(formula, names=eval_names)
        except Exception:
            pass
        return 0.0

    # 2. Foreign Key Check
    parent_table = constraints.get("parent_table")
    parent_field = constraints.get("parent_field")
    if parent_table and parent_field:
        if parent_temp_id and generated_pks:
            val = generated_pks.get((parent_table.lower(), parent_temp_id, parent_field.lower()))
            if val is not None:
                return val
            # Try case-insensitive parent table
            for (t, tid, f), v in generated_pks.items():
                if t == parent_table.lower() and tid == parent_temp_id:
                    return v
        # Fallback if parent_temp_id or generated_pks not found, we generate a fake parent ID or fallback
        p_prefix = parent_table[:3].upper()
        return f"{p_prefix}{random.randint(1, 100):03d}"

    generator_name = col.get("generator") or ""
    semantic_type = col.get("semantic_type") or ""
    datatype = col.get("datatype") or "string"
    
    c_min = constraints.get("min") or constraints.get("range_min")
    c_max = constraints.get("max") or constraints.get("range_max")
    allowed_values = constraints.get("allowed_values") or constraints.get("categories")
    
    is_date = (
        "date" in generator_name.lower() 
        or "date" in semantic_type.lower() 
        or "date" in col.get("name", "").lower() 
        or datatype == "date"
    )
    
    # 3. Category / Enum Generator
    if not is_date and ("category" in generator_name or "enum" in generator_name or allowed_values):
        if allowed_values:
            return random.choice(allowed_values)
        if "specialty" in col.get("name", "").lower():
            specialties = ["Oncology", "Cardiology", "Neurology", "Endocrinology", "Primary Care", "Rheumatology"]
            return random.choice(specialties)
        if "region" in col.get("name", "").lower():
            return random.choice(["Northeast", "Southeast", "Midwest", "West"])
        return random.choice(["Category A", "Category B", "Category C"])

    # 4. Date Generator
    if is_date:
        start_str = constraints.get("start_date") or "2020-01-01"
        end_str = constraints.get("end_date") or "2025-12-31"
        if isinstance(start_str, str):
            start_str = start_str.split("T")[0]
        if isinstance(end_str, str):
            end_str = end_str.split("T")[0]
        try:
            start_date = datetime.strptime(start_str, "%Y-%m-%d")
        except Exception:
            start_date = datetime(2020, 1, 1)
        try:
            end_date = datetime.strptime(end_str, "%Y-%m-%d")
        except Exception:
            end_date = datetime(2025, 12, 31)
            
        if start_date > end_date:
            start_date, end_date = end_date, start_date
            
        days = (end_date - start_date).days
        random_days = random.randint(0, max(0, days))
        res_date = start_date + timedelta(days=random_days)
        return res_date.strftime("%Y-%m-%d")

    # 5. Numeric Generators
    if "int" in generator_name or "integer" in generator_name or datatype == "integer" or datatype == "int":
        min_val = int(c_min) if c_min is not None else 1
        max_val = int(c_max) if c_max is not None else 1000
        if min_val > max_val:
            min_val, max_val = max_val, min_val
        return random.randint(min_val, max_val)

    if "float" in generator_name or "currency" in generator_name or "salary" in generator_name or datatype == "float":
        min_val = float(c_min) if c_min is not None else 1.0
        max_val = float(c_max) if c_max is not None else 1000.0
        if min_val > max_val:
            min_val, max_val = max_val, min_val
        return round(random.uniform(min_val, max_val), 2)

    # 6. Pattern / ID Generators
    pattern = col.get("pattern") or constraints.get("pattern_value")
    if pattern:
        pattern = normalize_pattern_template(pattern)
        match = re.search(r'\{seq:(\d+)\}', pattern)
        if match:
            padding = int(match.group(1))
            seq_str = f"{seq_num:0{padding}d}"
            return re.sub(r'\{seq:\d+\}', seq_str, pattern)
        else:
            return pattern.replace("{seq}", str(seq_num))

    is_id_col = (
        "id_generator" in generator_name 
        or col.get("name", "").lower().endswith("_id")
        or col.get("name", "").lower() == "id"
    )
    if is_id_col:
        prefix = constraints.get("prefix") or get_clean_id_prefix(col.get("name", ""))
        return f"{prefix}{seq_num:05d}"

    # 6b. Strict Constraints and Dynamic Domain Generators (Step 2 Factory)
    rules = {
        "semantic_type": semantic_type,
        "is_enum": not is_date and ("category" in generator_name or "enum" in generator_name or bool(allowed_values)),
        "allowed_values": allowed_values,
        "pattern": col.get("pattern") or constraints.get("pattern_value")
    }
    
    col_name_lower = col.get("name", "").lower()
    strict_types = {"SYSTEM_CODE", "CODE_PATTERN", "PERSON_NAME", "EMAIL", "PHONE", "DATE", "AMOUNT", "INTEGER"}
    is_strict = (
        semantic_type in strict_types
        or "code" in col_name_lower
        or "npi" in col_name_lower
        or "drg" in col_name_lower
        or "zip" in col_name_lower
        or rules["is_enum"]
        or rules["pattern"]
    )
    if is_strict:
        sdg = SyntheticDataGenerator()
        return sdg.generate_value(col.get("name", ""), rules)

    # 7. Semantic Generators via Faker (Dynamic via getattr)
    faker_methods = []
    
    # Try generator_name (e.g., "first_name_generator" -> "first_name")
    if generator_name:
        clean_gen = generator_name.replace("_generator", "").lower()
        faker_methods.append(clean_gen)
        if clean_gen == "phone":
            faker_methods.append("phone_number")
        if clean_gen == "zip":
            faker_methods.append("zipcode")

    # Try semantic_type (e.g., "PERSON_NAME" -> "name")
    if semantic_type:
        clean_sem = semantic_type.lower()
        faker_methods.append(clean_sem)
        if clean_sem in ["person_name", "full_name"]:
            faker_methods.append("name")
        if clean_sem == "phone":
            faker_methods.append("phone_number")
        if clean_sem == "zip":
            faker_methods.append("zipcode")
            
    # Try column name itself
    col_name_lower = col.get("name", "").lower()
    faker_methods.append(col_name_lower)
    if col_name_lower == "phone":
        faker_methods.append("phone_number")
    if col_name_lower == "zip":
        faker_methods.append("zipcode")

    # Dynamically find and call the first matching Faker method
    for method in faker_methods:
        if hasattr(fake, method) and callable(getattr(fake, method)):
            if method == "email":
                name_val = None
                for k, v in row_so_far.items():
                    if "name" in k.lower():
                        name_val = v
                        break
                if name_val:
                    clean_name = name_val.lower().replace(" ", ".")
                    return f"{clean_name}{random.randint(1,999)}@example.com"
                return fake.email()
            if method == "address":
                return fake.address().replace("\n", ", ")
            return getattr(fake, method)()

    # Special fallbacks
    if "product" in generator_name or semantic_type in ["product", "PRODUCT"]:
        pharma_products = ["Lipitor", "Humira", "Keytruda", "Revlimid", "Eliquis", "Imbruvica", "Stelara", "Eylea", "Biktarvy", "Xarelto"]
        return random.choice(pharma_products)
        
    if "boolean" in generator_name or datatype == "boolean":
        return random.choice([True, False])

    # Default fallbacks
    if datatype == "integer":
        return random.randint(1, 100)
    if datatype == "float":
        return round(random.uniform(1.0, 100.0), 2)
    if datatype == "boolean":
        return random.choice([True, False])
        
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))


# ============================================================
# BLUEPRINT-BASED RELATIONAL GENERATION
# ============================================================

def get_sheets_in_generation_order(entities_plan: dict, blueprint: dict) -> list:
    """Sorts sheet names topologically based on cross-table dependencies."""
    visited = set()
    order = []
    
    def visit(sheet_name):
        if sheet_name in visited:
            return
        entity_info = entities_plan.get(sheet_name) or {}
        deps = entity_info.get("dependencies", [])
        for dep in deps:
            if dep in entities_plan:
                visit(dep)
        visited.add(sheet_name)
        order.append(sheet_name)

    for sheet_name in entities_plan:
        visit(sheet_name)
        
    # Append any remaining sheets not in entities_plan
    for sheet in blueprint.get("sheets", []):
        s_name = sheet["sheet_name"]
        if s_name not in visited:
            visited.add(s_name)
            order.append(s_name)
            
    return order


def generate_dataset_from_blueprints(blueprint: dict, plan: dict, inst_plan: dict, batch_size: Optional[int] = None) -> dict:
    """
    Generates a full relational dataset from blueprints, plans, and parent-child allocations.
    """
    entities_plan = inst_plan.get("entities", {})
    sheets_order = get_sheets_in_generation_order(entities_plan, blueprint)
    
    # Map sheet name to columns list
    blueprint_sheets = {sheet["sheet_name"].lower(): sheet for sheet in blueprint.get("sheets", [])}
    # Map sheet name to step plan list
    plan_sheets = {sheet["sheet_name"].lower(): sheet for sheet in plan.get("sheets", [])}
    
    generated_dataset = {}
    generated_pks = {}  # (sheet_name_lower, instance_temp_id, col_name_lower) -> value
    unique_registry = {}  # (sheet_name_lower, col_name_lower) -> set of values
    
    for s_name in sheets_order:
        s_name_lower = s_name.lower()
        bp_sheet = blueprint_sheets.get(s_name_lower)
        if not bp_sheet:
            continue
            
        if bp_sheet.get("is_empty"):
            generated_dataset[s_name] = []
            continue
            
        # Get column step plans and sort by step then priority
        plan_sheet = plan_sheets.get(s_name_lower) or {}
        column_steps = plan_sheet.get("plan", [])
        sorted_column_steps = sorted(column_steps, key=lambda x: (x.get("step", 1), x.get("priority", 1)))
        
        # Build map of col_name -> blueprint column definition
        cols_definitions = {col["name"].lower(): col for col in bp_sheet.get("columns", [])}
        
        # Get planned instances
        entity_info = entities_plan.get(s_name) or {}
        instances = entity_info.get("instances", [])
        if batch_size is not None:
            instances = instances[:batch_size]
            
        sheet_rows = []
        for idx, instance in enumerate(instances):
            row = {}
            for step in sorted_column_steps:
                col_name = step["column"]
                col_def = cols_definitions.get(col_name.lower())
                if not col_def:
                    continue
                    
                # Determine parent details if it is a foreign key
                constraints = col_def.get("constraints", {}) or {}
                parent_table = constraints.get("parent_table")
                parent_temp_id = None
                if parent_table:
                    parent_temp_id = instance.get("parents", {}).get(parent_table)
                    if not parent_temp_id:
                        # Case-insensitive parent table check
                        for pk, pv in instance.get("parents", {}).items():
                            if pk.lower() == parent_table.lower():
                                parent_temp_id = pv
                                break
                                
                col_key = (s_name_lower, col_name.lower())
                is_unique = col_def.get("unique", False)
                
                if is_unique:
                    if col_key not in unique_registry:
                        unique_registry[col_key] = set()
                    
                    val = None
                    for attempt in range(100):
                        val = generate_column_value(col_def, row, idx, parent_temp_id, generated_pks)
                        if val not in unique_registry[col_key]:
                            unique_registry[col_key].add(val)
                            break
                    else:
                        if isinstance(val, str):
                            val = f"{val}_{uuid.uuid4().hex[:6]}"
                        elif isinstance(val, int):
                            val = val + random.randint(1000, 9999)
                        unique_registry[col_key].add(val)
                else:
                    val = generate_column_value(col_def, row, idx, parent_temp_id, generated_pks)
                    
                row[col_name] = val
                # Register values in generated_pks for downstream lookups
                generated_pks[(s_name_lower, instance["id"], col_name.lower())] = val
                
            sheet_rows.append(row)
            
        # Store in output dataset (use correct original case of sheet name)
        generated_dataset[s_name] = sheet_rows
        
    return {
        "dataset": generated_dataset,
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "sheets_generated": list(generated_dataset.keys())
        }
    }


fake = Faker(['en_US'])

class DynamicReflectiveFactory:
    def __init__(self):
        # Master US Clinical Standard Reference Arrays (Dynamic fallback mapping layers)
        self.us_clinical_maps = {
            "marital_status": [{"code": "S", "desc": "Single"}, {"code": "M", "desc": "Married"}, {"code": "D", "desc": "Divorced"}, {"code": "W", "desc": "Widowed"}],
            "employment_status": [{"code": "1", "desc": "Full-Time"}, {"code": "2", "desc": "Part-Time"}, {"code": "3", "desc": "Unemployed"}],
            "cpt_codes": ["99213", "99214", "93000", "70450", "99283", "85025"],
            "cpt_descs": ["Office visit evaluation established patient, 15-29 min", "Office visit evaluation established patient, 30-39 min", "Routine Electrocardiogram tracing with report"],
            "icd_codes": ["I10", "E11.9", "M54.50", "J06.9", "Z00.00"],
            "icd_descs": ["Essential (primary) hypertension", "Type 2 diabetes mellitus without complications", "Low back pain, unspecified site"]
        }

    def generate_value(self, col_name: str, rules: Dict[str, Any], row_idx: int = 0, relational_pools: Dict[str, List[Any]] = None) -> Any:
        provider = str(rules.get("semantic_provider", "generic_text")).lower().strip()
        context = str(rules.get("medical_context_tag", "none")).lower().strip()
        max_len = rules.get("max_length", 255) or 255
        col_clean = str(col_name).lower().strip()

        # --- PHASE 1: REFERENTIAL FOREIGN KEY POOLS INTEGRITY SYNC ---
        if provider == "foreign_key" and relational_pools and col_clean in relational_pools:
            if relational_pools[col_clean]: return random.choice(relational_pools[col_clean])
            return row_idx + 1

        # --- PHASE 2: EXCLUSIVE DESCRIPTION AI POOLS EXTRACTION RESOLUTION ---
        if provider == "dynamic_enum_pool" and rules.get("dynamic_samples"):
            samples = rules["dynamic_samples"]
            return str(samples[row_idx % len(samples)])

        # --- PHASE 3: US LOCALIZED GEOGRAPHICAL & DEMOGRAPHIC FACHRY ---
        if provider == "us_person_name":
            return fake.name() # Returns perfectly authentic US identities: 'Sarah Jenkins', 'Matthew Vance'
            
        elif provider == "us_phone_number":
            # Returns strictly formatted US standard communication strings layouts (e.g. 512-555-0143)
            return fake.phone_number() if max_len >= 15 else f"{random.randint(201, 999)}-555-{random.randint(1000, 9999)}"
            
        elif provider == "us_location_address":
            if "state" in col_clean: return fake.state_abbr() # Perfect US state structural tokens: CA, NY, TX, FL
            if "county" in col_clean: return fake.city() + " County"
            return fake.city() if "city" in col_clean else fake.street_address()
            
        elif provider == "us_zip_code":
            return fake.zipcode() # Outputs real 5-digit US postal layout grids (e.g. 90210, 10001)

        # --- PHASE 4: REFINED TECHNICAL CLINICAL CODES AUTO-PROVIST ---
        elif provider == "us_medical_code" or context != "none":
            if context == "cpt":
                return random.choice(self.us_clinical_maps["cpt_descs"]) if "desc" in col_clean else random.choice(self.us_clinical_maps["cpt_codes"])
            elif context == "icd_diagnosis":
                return random.choice(self.us_clinical_maps["icd_descs"]) if "desc" in col_clean else random.choice(self.us_clinical_maps["icd_codes"])
            elif context == "npi":
                return "".join(random.choices(string.digits, k=10)) # Real 10-digit National Provider Identifier
            elif context in ["drg", "bill_type"]:
                return "".join(random.choices(string.digits, k=3))
            elif context in ["marital_status", "employment_status"]:
                pool = self.us_clinical_maps.get(context, self.us_clinical_maps["marital_status"])
                selected = pool[row_idx % len(pool)]
                return str(selected["desc"]) if "desc" in col_clean else str(selected["code"])

        # Core non-regional fallbacks
        elif provider == "primary_key" or col_clean == "record_id" or col_clean.endswith("_id"):
            return row_idx + 1
        elif provider == "us_email" or "email" in col_clean:
            return fake.ascii_email()
        elif provider == "date" or "date" in col_clean:
            return str(fake.date_between(start_date='-3y', end_date='today'))
        elif provider == "amount" or any(x in col_clean for x in ["charge", "cost", "payment", "salary"]):
            return round(random.uniform(45.00, 7500.00), 2)

        # Truncation limits shield layer execution
        generated_val = fake.word()
        if isinstance(generated_val, str) and len(generated_val) > max_len:
            generated_val = generated_val[:max_len].strip()
        return generated_val
