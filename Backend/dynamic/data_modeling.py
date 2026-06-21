"""
Universal Data Modeling Engine — Phase 6

Merges blueprint details, plans, and relationship graphs into a unified Generation Model.
Calculates entity counts, parent-child relationships, and distribution stubs.
"""

import os
import json
import uuid
import logging
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any, Set

# Setup local logger
logger = logging.getLogger("data_modeling")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)


@dataclass
class DistributionPlaceholder:
    """Placeholder for statistical generation configuration."""
    type: str = "Uniform"  # Uniform, Normal, Poisson, Custom
    parameters: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class EntityModel:
    """Represents a single sheet/table as a data modeling entity."""
    entity_name: str
    primary_key: Optional[str]
    relationships: List[dict] = field(default_factory=list)
    estimated_count: int = 100
    dependencies: List[str] = field(default_factory=list)
    distribution: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


# ============================================================
# DATA MODELING CORE ENGINE
# ============================================================

def build_data_model(blueprint: dict, plan: Optional[dict], graph: Optional[dict]) -> dict:
    """
    Integrates blueprint, plan, and relationship graph into a final Generation Model.
    
    Output structure:
        {
            "model_id": str,
            "source_blueprint_id": str,
            "filename": str,
            "entities": {
                "sheet_name": { EntityModel... }
            },
            "relationships": [...],
            "parent_child_mappings": { parent_table: [child_tables...] }
        }
    """
    if not blueprint or "sheets" not in blueprint:
        logger.error("Invalid blueprint provided to data modeling engine.")
        raise ValueError("Cannot construct data model from an empty or invalid blueprint.")

    filename = blueprint.get("filename", "unknown")
    blueprint_id = blueprint.get("blueprint_id", None)
    logger.info(f"Building generation data model for '{filename}'...")

    relationships_list = graph.get("relationships", []) if graph else []

    # Map sheets/entities
    entities: Dict[str, EntityModel] = {}
    
    # Track child-to-parents and parent-to-children relationships for hierarchy resolution
    parent_to_children: Dict[str, List[str]] = {}
    child_to_parents: Dict[str, List[str]] = {}

    for sheet in blueprint.get("sheets", []):
        sheet_name = sheet.get("sheet_name", "unknown")
        is_empty = sheet.get("is_empty", False)
        if is_empty:
            continue

        parent_to_children[sheet_name] = []
        child_to_parents[sheet_name] = []

    # Populate parent-child links from relationships
    for rel in relationships_list:
        parent = rel.get("parent")
        child = rel.get("child")
        if parent in parent_to_children and child in parent_to_children:
            parent_to_children[parent].append(child)
            child_to_parents[child].append(parent)

    # Calculate estimated record counts and distributions
    # Base rule: Parent entities (no parents) get 100 rows by default.
    # Child entities get scaled counts based on relationship cardinality:
    # - 1:M relationship -> multiplier = 3x, Poisson distribution parameter mean=3
    # - 1:1 relationship -> multiplier = 1x, Uniform distribution
    estimated_counts: Dict[str, int] = {}
    distributions: Dict[str, dict] = {}

    # Simple topological traversal of tables to calculate counts
    # Resolve roots first
    roots = [t for t, parents in child_to_parents.items() if len(parents) == 0]
    roots.sort()

    queue = list(roots)
    visited = set()

    for r in roots:
        estimated_counts[r] = 100
        distributions[r] = DistributionPlaceholder(type="Uniform").to_dict()

    while queue:
        curr = queue.pop(0)
        if curr in visited:
            continue
        visited.add(curr)

        curr_count = estimated_counts.get(curr, 100)

        # Look at children
        for rel in relationships_list:
            if rel.get("parent") == curr:
                child = rel.get("child")
                cardinality = rel.get("cardinality", "1:M")
                
                # Determine multiplier and distribution placeholder
                if cardinality == "1:M":
                    multiplier = 3
                    dist = DistributionPlaceholder(type="Poisson", parameters={"mean": 3.0}).to_dict()
                elif cardinality == "1:1":
                    multiplier = 1
                    dist = DistributionPlaceholder(type="Uniform").to_dict()
                else:
                    multiplier = 2
                    dist = DistributionPlaceholder(type="Normal", parameters={"mu": 2.0, "sigma": 0.5}).to_dict()

                child_est = curr_count * multiplier
                # Take max if child has multiple parents
                if child in estimated_counts:
                    estimated_counts[child] = max(estimated_counts[child], child_est)
                else:
                    estimated_counts[child] = child_est
                    distributions[child] = dist

                if child not in visited:
                    queue.append(child)

    # Catch any leftover tables not in traversal (e.g. circular loops)
    for sheet in blueprint.get("sheets", []):
        name = sheet.get("sheet_name", "unknown")
        if not sheet.get("is_empty", False) and name not in estimated_counts:
            estimated_counts[name] = 100
            distributions[name] = DistributionPlaceholder(type="Uniform").to_dict()

    # Re-build final EntityModel entries
    for sheet in blueprint.get("sheets", []):
        sheet_name = sheet.get("sheet_name", "unknown")
        if sheet.get("is_empty", False):
            continue

        columns = sheet.get("columns", [])
        
        # Resolve PK name
        pk_name = None
        # Try to find PK from relationship graph
        for rel in relationships_list:
            if rel.get("parent") == sheet_name:
                pk_name = rel.get("pk")
                break
            elif rel.get("child") == sheet_name:
                # Child tables might have their own PK. Let's look for one in columns
                pass

        if not pk_name:
            # Fallback PK detection
            from dynamic.relationship_discovery import discover_primary_key
            discovered_pk = discover_primary_key(sheet_name, columns)
            pk_name = discovered_pk["name"] if discovered_pk else None

        # Build list of relationships for this entity
        entity_relationships = [r for r in relationships_list if r.get("parent") == sheet_name or r.get("child") == sheet_name]

        # Dependencies are sheet-level parent dependencies
        dependencies = child_to_parents.get(sheet_name, [])

        entities[sheet_name] = EntityModel(
            entity_name=sheet_name,
            primary_key=pk_name,
            relationships=entity_relationships,
            estimated_count=estimated_counts.get(sheet_name, 100),
            dependencies=dependencies,
            distribution=distributions.get(sheet_name, DistributionPlaceholder().to_dict())
        ).to_dict()

    model = {
        "source_blueprint_id": blueprint_id,
        "filename": filename,
        "entities": entities,
        "relationships": relationships_list,
        "parent_child_mappings": parent_to_children
    }

    logger.info(f"Generation model built successfully for '{filename}'.")
    return model


# ============================================================
# DATA MODEL MANAGER — Persistence Layer
# ============================================================

class DataModelManager:
    """
    Manages saving, loading, listing, and deleting of generation models on disk.
    """

    def __init__(self, storage_dir: Optional[str] = None):
        if storage_dir is None:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            self.storage_dir = os.path.join(current_dir, "data_models")
        else:
            self.storage_dir = storage_dir

        os.makedirs(self.storage_dir, exist_ok=True)
        self._cache: Dict[str, dict] = {}
        self._load_all_from_disk()

    def _load_all_from_disk(self):
        """Loads all data model JSON files from disk into memory cache."""
        try:
            for filename in os.listdir(self.storage_dir):
                if filename.endswith(".json"):
                    model_id = filename.rsplit(".", 1)[0]
                    file_path = os.path.join(self.storage_dir, filename)
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            self._cache[model_id] = json.load(f)
                    except Exception as e:
                        logger.warning(f"Failed to load data model {filename}: {e}")
        except Exception as e:
            logger.error(f"Error accessing data models directory: {e}")

    def save_model(self, model: dict, model_id: Optional[str] = None) -> str:
        """Saves a data model to disk and cache."""
        if model_id is None:
            model_id = str(uuid.uuid4())

        model["model_id"] = model_id
        self._cache[model_id] = model

        file_path = os.path.join(self.storage_dir, f"{model_id}.json")
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(model, f, indent=4, ensure_ascii=False, default=str)
            logger.info(f"Successfully saved generation data model ID {model_id} to disk.")
        except Exception as e:
            logger.error(f"Failed to save data model {model_id}: {e}")
            raise RuntimeError(f"Failed to persist generation data model: {str(e)}")

        return model_id

    def get_model(self, model_id: str) -> Optional[dict]:
        """Retrieves a data model by its ID."""
        return self._cache.get(model_id)

    def list_models(self) -> List[dict]:
        """Lists metadata for all stored models."""
        return [
            {
                "model_id": mid,
                "source_blueprint_id": m.get("source_blueprint_id", None),
                "filename": m.get("filename", "unknown"),
                "entity_count": len(m.get("entities", {}))
            }
            for mid, m in self._cache.items()
        ]

    def delete_model(self, model_id: str) -> bool:
        """Deletes a data model from cache and disk."""
        if model_id in self._cache:
            del self._cache[model_id]
            file_path = os.path.join(self.storage_dir, f"{model_id}.json")
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    logger.info(f"Deleted data model file {file_path}")
                except Exception as e:
                    logger.error(f"Failed to delete data model file {file_path}: {e}")
            return True
        return False
