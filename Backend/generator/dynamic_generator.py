from dynamic import uis_builder
import queue
import time
import threading
import random
import re
import string
from datetime import datetime, timedelta
from faker import Faker
from simpleeval import simple_eval
from dynamic.schema_reader import normalize_pattern_template

fake = Faker()

class DynamicGenerator:
    def __init__(self):
        # Using a thread-safe queue to hold items dynamically
        self._queue = queue.Queue()
        # A flag to signal when no more items will ever be added
        self._done_signal = threading.Event()

    def add_item(self, item):
        """Dynamically add a new item to the generator stream at runtime."""
        if self._done_signal.is_set():
            raise RuntimeError("Cannot add items; the generator has been closed.")
        self._queue.put(item)

    def close(self):
        """Signal that no more items will be added. 
        The generator will terminate gracefully once the queue is empty.
        """
        self._done_signal.set()

    def generator(self, timeout=0.1):
        """The core generator function that yields items dynamically."""
        while True:
            try:
                # Wait for an item to appear in the queue
                item = self._queue.get(timeout=timeout)
                yield item
                self._queue.task_done()
            except queue.Empty:
                # If the queue is empty, check if we received the stop signal
                if self._done_signal.is_set():
                    break
                # Otherwise, continue waiting for new data to arrive dynamically
                continue


# ============================================================
# DYNAMIC SCHEMA DATA GENERATION
# ============================================================

def get_tables_in_generation_order(tables: list) -> list:
    """Topologically sorts tables based on foreign key references to parent tables."""
    table_map = {t["table_name"].lower(): t for t in tables}
    visited = set()
    order = []
    
    def visit(table_name):
        if table_name in visited:
            return
        table = table_map.get(table_name)
        if table:
            for field in table.get("fields", []):
                if field.get("type") == "foreign_key":
                    parent = field.get("parent_table")
                    if parent and parent.lower() in table_map:
                        visit(parent.lower())
        visited.add(table_name)
        order.append(table_name)

    for t in tables:
        visit(t["table_name"].lower())
        
    return [table_map[name] for name in order if name in table_map]


def generate_field_value(field: dict, row_so_far: dict, seq_num: int, parent_rows_map: dict, child_row_idx: int) -> any:
    """Generates a value for a specific field based on its type and constraints."""
    field_type = field.get("type", "faker")

    # 1. Calculated (Formula)
    if field_type == "calculated":
        formula = field.get("formula")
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

    # 2. Foreign Key
    if field_type == "foreign_key":
        parent_table = field.get("parent_table")
        parent_field = field.get("parent_field")
        if parent_table and parent_field:
            p_table_key = parent_table.lower()
            parent_rows = parent_rows_map.get(p_table_key, [])
            if parent_rows:
                # Map child row to parent row index uniformly
                parent_row_idx = child_row_idx % len(parent_rows)
                parent_row = parent_rows[parent_row_idx]
                for k, v in parent_row.items():
                    if k.lower() == parent_field.lower():
                        return v
        # Fallback if parent table is empty or parent field not found
        p_prefix = parent_table[:3].upper() if parent_table else "FK"
        return f"{p_prefix}{random.randint(1000, 9999)}"

    # 3. Pattern
    if field_type == "pattern":
        pattern = field.get("pattern_value") or ""
        pattern = normalize_pattern_template(pattern)
        seq_start = field.get("seq_start", 1001)
        current_seq = seq_start + seq_num
        if pattern:
            match = re.search(r'\{seq:(\d+)\}', pattern)
            if match:
                padding = int(match.group(1))
                seq_str = f"{current_seq:0{padding}d}"
                return re.sub(r'\{seq:\d+\}', seq_str, pattern)
            else:
                return pattern.replace("{seq}", str(current_seq))
        return f"VAL{current_seq}"

    # 4. Category (Enum)
    if field_type == "category":
        values = field.get("values")
        if values:
            if field.get("allow_multiple"):
                sep = field.get("separator", "|")
                k_val = random.randint(1, min(3, len(values)))
                selected = random.sample(values, k=k_val)
                return sep.join(selected)
            return random.choice(values)
        return "Category A"

    # 5. Date
    if field_type == "date":
        start_str = field.get("start_date") or "2020-01-01"
        end_str = field.get("end_date") or "2025-12-31"
        try:
            start_date = datetime.strptime(start_str.split("T")[0], "%Y-%m-%d")
        except Exception:
            start_date = datetime(2020, 1, 1)
        try:
            end_date = datetime.strptime(end_str.split("T")[0], "%Y-%m-%d")
        except Exception:
            end_date = datetime(2025, 12, 31)
            
        if start_date > end_date:
            start_date, end_date = end_date, start_date
            
        days = (end_date - start_date).days
        random_days = random.randint(0, max(0, days))
        res_date = start_date + timedelta(days=random_days)
        
        fmt = field.get("format") or "%Y-%m-%d"
        fmt = fmt.replace("YYYY", "%Y").replace("MM", "%m").replace("DD", "%d").replace("YYYY-MM-DD", "%Y-%m-%d")
        try:
            return res_date.strftime(fmt)
        except Exception:
            return res_date.strftime("%Y-%m-%d")

    # 6. Numeric
    if field_type == "numeric":
        dist = field.get("distribution") or "uniform"
        min_val = field.get("min_value")
        max_val = field.get("max_value")
        if min_val is None: min_val = 1
        if max_val is None: max_val = 100
        
        if min_val > max_val:
            min_val, max_val = max_val, min_val
            
        if dist == "integer":
            return random.randint(int(min_val), int(max_val))
        elif dist == "normal":
            mean = field.get("mean", 50.0)
            std_dev = field.get("std_dev", 10.0)
            val = random.normalvariate(mean, std_dev)
            val = max(min_val, min(max_val, val))
            return round(val, 2)
        else: # uniform
            return round(random.uniform(float(min_val), float(max_val)), 2)

    # 7. Faker / Fallback
    faker_type = field.get("faker_type") or field.get("semantic_type") or ""
    f_type_lower = faker_type.lower()
    
    if "first" in f_type_lower and "name" in f_type_lower:
        return fake.first_name()
    if "last" in f_type_lower and "name" in f_type_lower:
        return fake.last_name()
    if "name" in f_type_lower:
        return fake.name()
    if "email" in f_type_lower:
        name_val = None
        for k, v in row_so_far.items():
            if "name" in k.lower():
                name_val = v
                break
        if name_val:
            clean_name = name_val.lower().replace(" ", ".")
            return f"{clean_name}{random.randint(1,999)}@example.com"
        return fake.email()
    if "phone" in f_type_lower:
        return fake.phone_number()
    if "address" in f_type_lower:
        return fake.address().replace("\n", ", ")
    if "city" in f_type_lower:
        return fake.city()
    if "state" in f_type_lower:
        return fake.state()
    if "country" in f_type_lower:
        return fake.country()
    if "zip" in f_type_lower:
        return fake.zipcode()
    if "company" in f_type_lower:
        return fake.company()
    if "product" in f_type_lower:
        pharma_products = ["Lipitor", "Humira", "Keytruda", "Revlimid", "Eliquis", "Imbruvica", "Stelara", "Eylea", "Biktarvy", "Xarelto"]
        return random.choice(pharma_products)
    if "job" in f_type_lower or "title" in f_type_lower:
        return fake.job()
    if "salary" in f_type_lower or "balance" in f_type_lower or "amount" in f_type_lower:
        return round(random.uniform(50000, 150000), 2)
        
    try:
        if hasattr(fake, f_type_lower):
            func = getattr(fake, f_type_lower)
            return func()
    except Exception:
        pass
        
    return fake.word()


def generate_dynamic_dataset(custom_schema: dict) -> dict:
    """
    Generates synthetic data from a custom schema.
    Returns a dictionary mapping table name to a list of rows.
    """
    tables = custom_schema.get("tables", [])
    sorted_tables = get_tables_in_generation_order(tables)
    
    generated_dataset = {}
    unique_registry = {}  # (table_name, field_name) -> set of values
    
    for table in sorted_tables:
        t_name = table["table_name"].lower()
        row_count = table.get("row_count", 100)
        fields = table.get("fields", [])
        
        rows = []
        for i in range(row_count):
            row = {}
            for field in fields:
                f_name = field["name"]
                col_key = (t_name, f_name.lower())
                
                # Check for unique constraints if specified
                is_unique = field.get("unique", False)
                if is_unique:
                    if col_key not in unique_registry:
                        unique_registry[col_key] = set()
                    
                    val = None
                    for attempt in range(100):
                        val = generate_field_value(field, row, i, generated_dataset, i)
                        if val not in unique_registry[col_key]:
                            unique_registry[col_key].add(val)
                            break
                    else:
                        # Fallback to appending random suffix to guarantee uniqueness
                        if isinstance(val, str):
                            val = f"{val}_{uuid.uuid4().hex[:6]}"
                        elif isinstance(val, int):
                            val = val + random.randint(1000, 9999)
                        unique_registry[col_key].add(val)
                else:
                    val = generate_field_value(field, row, i, generated_dataset, i)
                
                row[f_name] = val
            rows.append(row)
        generated_dataset[t_name] = rows
        
    return generated_dataset