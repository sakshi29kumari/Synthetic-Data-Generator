"""
Universal Instance Planning Engine — Phase 7

Creates instance-level mock records (represented by temporary IDs) and defines
record-level child-to-parent allocation maps (Temporary Instance Graph) using strategies.
"""

import os
import json
import uuid
import logging
import random
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any, Set

# Setup local logger
logger = logging.getLogger("instance_planner")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)


@dataclass
class InstancePlanColumn:
    """Instance-level details for a specific entity."""
    entity: str
    planned_records: int
    instances: List[dict] = field(default_factory=list)  # List of { id: str, parents: { parent_entity: parent_id } }
    dependencies: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


# ============================================================
# INSTANCE PLANNING ENGINE
# ============================================================

def allocate_records(
    child_entity: str,
    child_count: int,
    parent_entity: str,
    parent_ids: List[str],
    strategy: str = "Uniform"
) -> Dict[str, str]:
    """
    Allocates child instances to parent instances based on the strategy.
    Returns a dict mapping child_id -> parent_id.
    """
    mapping = {}
    if not parent_ids:
        return mapping

    if strategy == "Uniform":
        # Distribute child records evenly
        parent_len = len(parent_ids)
        for i in range(child_count):
            child_id = f"{child_entity}_{i}"
            parent_id = parent_ids[i % parent_len]
            mapping[child_id] = parent_id

    elif strategy == "Random":
        # Random distribution
        random.seed(42)  # For deterministic tests
        for i in range(child_count):
            child_id = f"{child_entity}_{i}"
            parent_id = random.choice(parent_ids)
            mapping[child_id] = parent_id

    else:
        # Weighted, Custom, AI fallbacks (fallback to Uniform allocation)
        parent_len = len(parent_ids)
        for i in range(child_count):
            child_id = f"{child_entity}_{i}"
            parent_id = parent_ids[i % parent_len]
            mapping[child_id] = parent_id

    return mapping


def generate_instance_plan(data_model: dict, strategy: str = "Uniform") -> dict:
    """
    Converts a Data Model into an Instance Plan.
    
    Output structure:
        {
            "plan_id": str,
            "source_model_id": str,
            "filename": str,
            "entities": {
                "sheet_name": { InstancePlanColumn... }
            },
            "strategy": str
        }
    """
    if not data_model or "entities" not in data_model:
        logger.error("Invalid data model provided to instance planning engine.")
        raise ValueError("Cannot perform instance planning on an empty or invalid data model.")

    filename = data_model.get("filename", "unknown")
    model_id = data_model.get("model_id", None)
    logger.info(f"Generating instance-level allocation plan for '{filename}'...")

    entities_plans: Dict[str, dict] = {}
    
    # 1. First Pass: Generate temporary IDs for all tables
    entity_temp_ids: Dict[str, List[str]] = {}
    for name, entity in data_model.get("entities", {}).items():
        count = entity.get("estimated_count", 100)
        temp_ids = [f"{name}_{i}" for i in range(count)]
        entity_temp_ids[name] = temp_ids

    # 2. Second Pass: Allocate child records to parents
    for name, entity in data_model.get("entities", {}).items():
        count = entity.get("estimated_count", 100)
        dependencies = entity.get("dependencies", [])

        # Build list of instances
        instances = []
        
        # Build maps for each parent dependency
        parent_allocations: Dict[str, Dict[str, str]] = {}
        for parent in dependencies:
            if parent in entity_temp_ids:
                p_ids = entity_temp_ids[parent]
                alloc_map = allocate_records(name, count, parent, p_ids, strategy)
                parent_allocations[parent] = alloc_map

        for i in range(count):
            inst_id = f"{name}_{i}"
            inst_parents = {}
            for parent in dependencies:
                if parent in parent_allocations and inst_id in parent_allocations[parent]:
                    inst_parents[parent] = parent_allocations[parent][inst_id]

            instances.append({
                "id": inst_id,
                "parents": inst_parents
            })

        entities_plans[name] = InstancePlanColumn(
            entity=name,
            planned_records=count,
            instances=instances,
            dependencies=dependencies
        ).to_dict()

    plan = {
        "source_model_id": model_id,
        "filename": filename,
        "entities": entities_plans,
        "strategy": strategy
    }

    logger.info(f"Instance plan generated successfully for '{filename}'.")
    return plan


# ============================================================
# INSTANCE PLANNING MANAGER — Persistence Layer
# ============================================================

class InstancePlanningManager:
    """
    Manages saving, loading, listing, and deleting of instance plans on disk.
    """

    def __init__(self, storage_dir: Optional[str] = None):
        if storage_dir is None:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            self.storage_dir = os.path.join(current_dir, "instance_plans")
        else:
            self.storage_dir = storage_dir

        os.makedirs(self.storage_dir, exist_ok=True)
        self._cache: Dict[str, dict] = {}
        self._load_all_from_disk()

    def _load_all_from_disk(self):
        """Loads all instance planning JSON files from disk into memory cache."""
        try:
            for filename in os.listdir(self.storage_dir):
                if filename.endswith(".json"):
                    plan_id = filename.rsplit(".", 1)[0]
                    file_path = os.path.join(self.storage_dir, filename)
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            self._cache[plan_id] = json.load(f)
                    except Exception as e:
                        logger.warning(f"Failed to load instance plan {filename}: {e}")
        except Exception as e:
            logger.error(f"Error accessing instance plans directory: {e}")

    def save_plan(self, plan: dict, plan_id: Optional[str] = None) -> str:
        """Saves an instance plan to disk and cache."""
        if plan_id is None:
            plan_id = str(uuid.uuid4())

        plan["plan_id"] = plan_id
        self._cache[plan_id] = plan

        file_path = os.path.join(self.storage_dir, f"{plan_id}.json")
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(plan, f, indent=4, ensure_ascii=False, default=str)
            logger.info(f"Successfully saved instance plan ID {plan_id} to disk.")
        except Exception as e:
            logger.error(f"Failed to save instance plan {plan_id}: {e}")
            raise RuntimeError(f"Failed to persist instance plan: {str(e)}")

        return plan_id

    def get_plan(self, plan_id: str) -> Optional[dict]:
        """Retrieves an instance plan by its ID."""
        return self._cache.get(plan_id)

    def list_plans(self) -> List[dict]:
        """Lists metadata for all stored instance plans."""
        return [
            {
                "plan_id": pid,
                "source_model_id": pl.get("source_model_id", None),
                "filename": pl.get("filename", "unknown"),
                "entity_count": len(pl.get("entities", {})),
                "strategy": pl.get("strategy", "Uniform")
            }
            for pid, pl in self._cache.items()
        ]

    def delete_plan(self, plan_id: str) -> bool:
        """Deletes an instance plan from cache and disk."""
        if plan_id in self._cache:
            del self._cache[plan_id]
            file_path = os.path.join(self.storage_dir, f"{plan_id}.json")
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    logger.info(f"Deleted instance plan file {file_path}")
                except Exception as e:
                    logger.error(f"Failed to delete instance plan file {file_path}: {e}")
            return True
        return False
