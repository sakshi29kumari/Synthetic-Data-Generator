"""
Universal Relationship Discovery Engine — Phase 5

Automatically detects relationships, primary keys, foreign keys, and cardinalities
between sheets/tables in an uploaded schema or blueprint.
"""

import os
import json
import uuid
import logging
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any, Set

# Setup local logger
logger = logging.getLogger("relationship_discovery")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)


@dataclass
class Relationship:
    """Represents a single discovered relationship between two sheets."""
    parent: str
    child: str
    pk: str
    fk: str
    cardinality: str  # "1:1", "1:M", "M:1", "M:M", "Unknown"
    confidence: float

    def to_dict(self) -> dict:
        return asdict(self)


# ============================================================
# PRIMARY KEY DETECTION HEURISTICS
# ============================================================

def discover_primary_key(sheet_name: str, columns: List[dict]) -> Optional[Dict[str, Any]]:
    """
    Scans columns in a sheet and scores them as potential Primary Keys.
    Returns the best candidate: { "name": str, "confidence": float } or None.
    """
    best_candidate = None
    best_score = -1.0

    sheet_lower = sheet_name.lower()

    for col in columns:
        name = col.get("name", "")
        name_lower = name.lower()
        semantic_type = col.get("semantic_type", "").lower()
        unique = col.get("unique", False)
        nullable = col.get("nullable", True)

        score = 0.0

        # Heuristic 1: Name match
        if name_lower == "id":
            score += 0.8
        elif name_lower == f"{sheet_lower}_id" or name_lower == f"{sheet_lower}id":
            score += 0.9
        elif name_lower.endswith("_id") or name_lower.endswith("_code") or name_lower.endswith("uuid"):
            score += 0.6
            
        # Heuristic 2: Uniqueness
        if unique:
            score += 0.2
            
        # Heuristic 3: Nullability
        if not nullable:
            score += 0.1

        # Heuristic 4: Semantic type
        if semantic_type in ["employee_id", "patient_id", "customer_id", "order_id", "account_number"]:
            score += 0.8
        elif "id" in semantic_type or "code" in semantic_type or "key" in semantic_type:
            score += 0.4

        # Clamping score to 1.0 max
        score = min(score, 1.0)

        if score > best_score:
            best_score = score
            best_candidate = {
                "name": name,
                "confidence": score,
                "unique": unique,
                "nullable": nullable,
                "semantic_type": semantic_type
            }

    # Only return if confidence is high enough
    if best_candidate and best_score >= 0.4:
        return best_candidate

    return None


# ============================================================
# RELATIONSHIP DISCOVERY LOGIC
# ============================================================

def discover_relationships(blueprint: dict) -> dict:
    """
    Analyzes a multi-sheet blueprint to discover relationships between sheets.
    
    Output structure:
        {
            "graph_id": str,
            "source_blueprint_id": str,
            "filename": str,
            "relationships": [
                { parent, child, pk, fk, cardinality, confidence }
            ]
        }
    """
    if not blueprint or "sheets" not in blueprint:
        logger.error("Invalid blueprint provided for relationship discovery.")
        raise ValueError("Cannot perform relationship discovery on an empty or invalid blueprint.")

    filename = blueprint.get("filename", "unknown")
    blueprint_id = blueprint.get("blueprint_id", None)
    logger.info(f"Discovering relationships for blueprint '{filename}'...")

    # Step 1: Detect PKs for all non-empty sheets
    sheet_pks: Dict[str, dict] = {}
    sheet_columns: Dict[str, List[dict]] = {}

    for sheet in blueprint.get("sheets", []):
        sheet_name = sheet.get("sheet_name", "unknown")
        is_empty = sheet.get("is_empty", False)
        if is_empty:
            continue

        cols = sheet.get("columns", [])
        sheet_columns[sheet_name] = cols
        
        pk = discover_primary_key(sheet_name, cols)
        if pk:
            sheet_pks[sheet_name] = pk
            logger.info(f"Detected Primary Key for '{sheet_name}': {pk['name']} (confidence={pk['confidence']:.2f})")

    relationships_list = []

    # Step 2: Cross-reference discovered PKs against other sheets to find Foreign Keys
    for parent_sheet, pk_info in sheet_pks.items():
        pk_name = pk_info["name"]
        pk_name_lower = pk_name.lower()
        parent_lower = parent_sheet.lower()

        for child_sheet, columns in sheet_columns.items():
            if parent_sheet == child_sheet:
                continue

            for col in columns:
                col_name = col.get("name", "")
                col_name_lower = col_name.lower()
                col_semantic = col.get("semantic_type", "").lower()
                
                # Check for Foreign Key Match Heuristics
                fk_score = 0.0

                # 1. Exact PK name match (e.g. customer_id in parent 'Customer' matches customer_id in child 'Order')
                if col_name_lower == pk_name_lower:
                    fk_score = 0.9
                # 2. Match '{parent_sheet}_id' (e.g., PK of 'Customer' is 'id', child has column 'customer_id')
                elif col_name_lower == f"{parent_lower}_id" or col_name_lower == f"{parent_lower}id":
                    fk_score = 0.85
                # 3. Match '{parent_sheet}_code' or similar
                elif col_name_lower == f"{parent_lower}_code" or col_name_lower == f"{parent_lower}code":
                    fk_score = 0.8
                # 4. Semantic type match
                elif col_semantic == pk_info["semantic_type"] and pk_info["semantic_type"] not in ["string", "integer", "float", "unknown", ""]:
                    fk_score = 0.85
                # 5. Partial substring match (e.g. CUST_ID in child, CUSTOMER_ID in parent)
                elif len(parent_lower) >= 4 and parent_lower[:4] in col_name_lower and col_name_lower.endswith("_id"):
                    fk_score = 0.7

                # If we detected a valid FK link
                if fk_score >= 0.5:
                    # Resolve Cardinality:
                    # If the FK in the child table is unique, it's 1:1. Otherwise, it's 1:M (one-to-many).
                    col_unique = col.get("unique", False)
                    cardinality = "1:1" if col_unique else "1:M"

                    # Calculate joint confidence
                    joint_confidence = round(pk_info["confidence"] * fk_score, 2)

                    rel = Relationship(
                        parent=parent_sheet,
                        child=child_sheet,
                        pk=pk_name,
                        fk=col_name,
                        cardinality=cardinality,
                        confidence=joint_confidence
                    )
                    relationships_list.append(rel.to_dict())
                    logger.info(f"Discovered relationship: {parent_sheet} -> {child_sheet} ({pk_name} -> {col_name}), Cardinality: {cardinality}, Confidence: {joint_confidence}")

    graph = {
        "source_blueprint_id": blueprint_id,
        "filename": filename,
        "relationships": relationships_list
    }

    return graph


# ============================================================
# RELATIONSHIP MANAGER — Persistence Layer
# ============================================================

class RelationshipManager:
    """
    Manages saving, loading, listing, and deleting discovered relationship graphs.
    """

    def __init__(self, storage_dir: Optional[str] = None):
        if storage_dir is None:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            self.storage_dir = os.path.join(current_dir, "relationships")
        else:
            self.storage_dir = storage_dir

        os.makedirs(self.storage_dir, exist_ok=True)
        self._cache: Dict[str, dict] = {}
        self._load_all_from_disk()

    def _load_all_from_disk(self):
        """Loads all relationship graph JSON files from disk into memory cache."""
        try:
            for filename in os.listdir(self.storage_dir):
                if filename.endswith(".json"):
                    graph_id = filename.rsplit(".", 1)[0]
                    file_path = os.path.join(self.storage_dir, filename)
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            self._cache[graph_id] = json.load(f)
                    except Exception as e:
                        logger.warning(f"Failed to load relationship graph {filename}: {e}")
        except Exception as e:
            logger.error(f"Error accessing relationships directory: {e}")

    def save_graph(self, graph: dict, graph_id: Optional[str] = None) -> str:
        """Saves a relationship graph to disk and cache."""
        if graph_id is None:
            graph_id = str(uuid.uuid4())

        graph["graph_id"] = graph_id
        self._cache[graph_id] = graph

        file_path = os.path.join(self.storage_dir, f"{graph_id}.json")
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(graph, f, indent=4, ensure_ascii=False, default=str)
            logger.info(f"Successfully saved relationship graph ID {graph_id} to disk.")
        except Exception as e:
            logger.error(f"Failed to save relationship graph {graph_id}: {e}")
            raise RuntimeError(f"Failed to persist relationship graph: {str(e)}")

        return graph_id

    def get_graph(self, graph_id: str) -> Optional[dict]:
        """Retrieves a relationship graph by its ID."""
        return self._cache.get(graph_id)

    def list_graphs(self) -> List[dict]:
        """Lists metadata for all stored relationship graphs."""
        return [
            {
                "graph_id": gid,
                "source_blueprint_id": gr.get("source_blueprint_id", None),
                "filename": gr.get("filename", "unknown"),
                "relationship_count": len(gr.get("relationships", []))
            }
            for gid, gr in self._cache.items()
        ]

    def delete_graph(self, graph_id: str) -> bool:
        """Deletes a relationship graph from cache and disk."""
        if graph_id in self._cache:
            del self._cache[graph_id]
            file_path = os.path.join(self.storage_dir, f"{graph_id}.json")
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    logger.info(f"Deleted relationship graph file {file_path}")
                except Exception as e:
                    logger.error(f"Failed to delete graph file {file_path}: {e}")
            return True
        return False
