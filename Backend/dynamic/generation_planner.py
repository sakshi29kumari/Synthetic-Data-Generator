"""
Universal Generation Planning Engine — Phase 4

Determines the order in which columns should be generated based on their dependencies.
Handles topological sorting, grouping independent columns into parallel steps.
"""

import os
import json
import uuid
import logging
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any, Set

# Setup local logger
logger = logging.getLogger("generation_planner")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)


@dataclass
class GenerationStep:
    """Represents a single column's plan details within the generation plan."""
    column: str
    step: int
    priority: int
    dependencies: List[str]
    generator: str

    def to_dict(self) -> dict:
        return asdict(self)


# ============================================================
# COLUMN CLASSIFICATION HELPERS
# ============================================================

INDEPENDENT_SEMANTICS = {"employee_id", "patient_id", "customer_id", "order_id", 
                         "account_number", "first_name", "last_name", "full_name",
                         "email", "phone", "address", "city", "state", "country", "zip_code"}

DEPENDENT_SEMANTICS = {"age", "dob", "total", "net_amount", "end_date", "tax", "balance"}


def classify_column_type(name: str, semantic_type: str, dependencies: List[str]) -> str:
    """
    Classify a column into:
    - 'Independent'
    - 'Dependent'
    - 'Future/Derived' (if it relies on other dynamic/derived properties in the future)
    """
    name_lower = name.lower()
    sem_lower = semantic_type.lower()
    
    # If there are dependencies, it's dependent
    if dependencies:
        return "Dependent"
    
    # Match semantic type or name patterns
    if sem_lower in DEPENDENT_SEMANTICS or any(x in name_lower for x in ["age", "total", "net", "amount"]):
        return "Dependent"
        
    if sem_lower in INDEPENDENT_SEMANTICS or any(x in name_lower for x in ["id", "name", "email", "phone"]):
        return "Independent"
        
    return "Independent"


# ============================================================
# TOPOLOGICAL SORTING & PLANNING LOGIC
# ============================================================

def resolve_dependencies(columns: List[dict]) -> Dict[str, Set[str]]:
    """
    Build a dependency mapping for each column name in the sheet.
    Supports:
    - Explicit 'depends_on' inside constraints or top level.
    - Legacy 'target' mappings inside the 'dependencies' list.
    """
    adj: Dict[str, Set[str]] = {col["name"]: set() for col in columns}

    # First pass: direct depends_on links
    for col in columns:
        name = col["name"]
        
        # 1. Check constraints.depends_on
        depends_on = col.get("constraints", {}).get("depends_on")
        if depends_on and isinstance(depends_on, list):
            for d in depends_on:
                if isinstance(d, str):
                    adj[name].add(d)
                    
        # 2. Check top-level depends_on
        top_depends = col.get("depends_on")
        if top_depends and isinstance(top_depends, list):
            for d in top_depends:
                if isinstance(d, str):
                    adj[name].add(d)

    # Second pass: check if any column specifies a dependency targeting another column
    # E.g. A has dependencies: [{"target": "B"}] -> B depends on A
    for col in columns:
        name = col["name"]
        dependencies_list = col.get("dependencies", [])
        if isinstance(dependencies_list, list):
            for dep in dependencies_list:
                if isinstance(dep, dict) and "target" in dep:
                    target_col = dep["target"]
                    if target_col in adj:
                        adj[target_col].add(name)

    return adj


def generate_sheet_plan(sheet_name: str, columns: List[dict]) -> List[dict]:
    """
    Generates a generation plan for a single sheet using topological sorting.
    Groups independent/ready columns into parallel steps.
    """
    if not columns:
        return []

    # Build adjacency list of dependencies: column -> set of columns it depends on
    dependencies_map = resolve_dependencies(columns)
    
    # Keep copy for final plan output representation
    final_deps = {k: list(v) for k, v in dependencies_map.items()}

    # Graph setup for Kahn's algorithm or BFS level generation
    # in_degree represents how many columns must be generated before key column
    in_degree = {col["name"]: len(dependencies_map[col["name"]]) for col in columns}
    
    # Adjacency list: from dependency -> list of dependent columns
    adj_list: Dict[str, List[str]] = {col["name"]: [] for col in columns}
    for col_name, deps in dependencies_map.items():
        for d in deps:
            if d in adj_list:
                adj_list[d].append(col_name)

    # Queue of nodes with no incoming dependencies (ready to generate)
    # We will sort alphabetically for deterministic behavior
    current_level = [col["name"] for col in columns if in_degree[col["name"]] == 0]
    current_level.sort()

    steps_plan = []
    step_num = 1
    visited_count = 0

    col_by_name = {col["name"]: col for col in columns}

    while current_level:
        next_level = []
        for node in current_level:
            visited_count += 1
            col_info = col_by_name[node]
            
            # Independent priority is 1 (Step 1), dependent priorities equal step number
            priority = 1 if step_num == 1 else step_num
            
            step_obj = GenerationStep(
                column=node,
                step=step_num,
                priority=priority,
                dependencies=final_deps[node],
                generator=col_info.get("generator", "string_generator")
            )
            steps_plan.append(step_obj.to_dict())

            for neighbor in adj_list[node]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    next_level.append(neighbor)
        
        next_level.sort()
        current_level = next_level
        step_num += 1

    # Check for circular dependencies
    if visited_count < len(columns):
        logger.warning(f"Circular dependency detected in sheet '{sheet_name}'. Fallback to simple ordering.")
        # Fallback: put remaining columns in a final step
        remaining = [col["name"] for col in columns if col["name"] not in [s["column"] for s in steps_plan]]
        remaining.sort()
        for node in remaining:
            col_info = col_by_name[node]
            step_obj = GenerationStep(
                column=node,
                step=step_num,
                priority=step_num,
                dependencies=final_deps[node],
                generator=col_info.get("generator", "string_generator")
            )
            steps_plan.append(step_obj.to_dict())

    return steps_plan


def generate_plan(blueprint: dict) -> dict:
    """
    Converts a Blueprint into a Generation Plan.
    
    Input structure:
        { blueprint_id, source_schema_id, filename, file_type, sheets: [ { sheet_name, columns: [...] } ] }
        
    Output structure:
        { plan_id, source_blueprint_id, filename, file_type, sheets: [ { sheet_name, is_empty, plan: [...] } ] }
    """
    if not blueprint or "sheets" not in blueprint:
        logger.error("Invalid or empty blueprint provided to planning engine.")
        raise ValueError("Cannot generate plan from an empty or invalid blueprint.")

    filename = blueprint.get("filename", "unknown")
    logger.info(f"Generating execution plan for blueprint of '{filename}'...")

    plan_sheets = []

    for sheet in blueprint.get("sheets", []):
        sheet_name = sheet.get("sheet_name", "unknown")
        is_empty = sheet.get("is_empty", False)

        if is_empty:
            plan_sheets.append({
                "sheet_name": sheet_name,
                "is_empty": True,
                "plan": [],
            })
            continue

        columns = sheet.get("columns", [])
        sheet_plan = generate_sheet_plan(sheet_name, columns)

        plan_sheets.append({
            "sheet_name": sheet_name,
            "is_empty": False,
            "plan": sheet_plan,
        })

    plan = {
        "source_blueprint_id": blueprint.get("blueprint_id", None),
        "filename": filename,
        "file_type": blueprint.get("file_type", "unknown"),
        "sheets": plan_sheets,
    }

    logger.info(f"Generation plan completed successfully for '{filename}'.")
    return plan


# ============================================================
# PLANNING MANAGER — Persistence Layer
# ============================================================

class PlanningManager:
    """
    Manages storage, retrieval, listing, and deletion of generation plans.
    """

    def __init__(self, storage_dir: Optional[str] = None):
        if storage_dir is None:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            self.storage_dir = os.path.join(current_dir, "generation_plans")
        else:
            self.storage_dir = storage_dir

        os.makedirs(self.storage_dir, exist_ok=True)
        self._cache: Dict[str, dict] = {}
        self._load_all_from_disk()

    def _load_all_from_disk(self):
        """Loads all planning JSON files from disk into cache."""
        try:
            for filename in os.listdir(self.storage_dir):
                if filename.endswith(".json"):
                    plan_id = filename.rsplit(".", 1)[0]
                    file_path = os.path.join(self.storage_dir, filename)
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            self._cache[plan_id] = json.load(f)
                    except Exception as e:
                        logger.warning(f"Failed to load plan {filename} from disk: {e}")
        except Exception as e:
            logger.error(f"Error accessing planning storage directory: {e}")

    def save_plan(self, plan: dict, plan_id: Optional[str] = None) -> str:
        """Persists a generation plan to disk and cache."""
        if plan_id is None:
            plan_id = str(uuid.uuid4())

        plan["plan_id"] = plan_id
        self._cache[plan_id] = plan

        file_path = os.path.join(self.storage_dir, f"{plan_id}.json")
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(plan, f, indent=4, ensure_ascii=False, default=str)
            logger.info(f"Successfully saved generation plan ID {plan_id} to disk.")
        except Exception as e:
            logger.error(f"Failed to save plan {plan_id} to disk: {e}")
            raise RuntimeError(f"Failed to persist plan on disk: {str(e)}")

        return plan_id

    def get_plan(self, plan_id: str) -> Optional[dict]:
        """Retrieves a generation plan by its ID."""
        return self._cache.get(plan_id)

    def list_plans(self) -> List[dict]:
        """Returns summary metadata for all stored plans."""
        return [
            {
                "plan_id": pid,
                "source_blueprint_id": pl.get("source_blueprint_id", None),
                "filename": pl.get("filename", "unknown"),
                "file_type": pl.get("file_type", "unknown"),
                "sheet_count": len(pl.get("sheets", [])),
            }
            for pid, pl in self._cache.items()
        ]

    def delete_plan(self, plan_id: str) -> bool:
        """Deletes a generation plan from cache and disk."""
        if plan_id in self._cache:
            del self._cache[plan_id]
            file_path = os.path.join(self.storage_dir, f"{plan_id}.json")
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    logger.info(f"Deleted plan file {file_path}")
                except Exception as e:
                    logger.error(f"Failed to delete plan file {file_path}: {e}")
            return True
        return False
