"""
Unit tests for Universal Relationship Discovery Engine — Phase 5
"""

import unittest
import os
import shutil
import tempfile
from dynamic.relationship_discovery import (
    discover_primary_key,
    discover_relationships,
    RelationshipManager
)

class TestRelationshipDiscovery(unittest.TestCase):

    def setUp(self):
        # Temp directory for manager tests
        self.test_dir = tempfile.mkdtemp()
        self.manager = RelationshipManager(storage_dir=self.test_dir)

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_pk_discovery(self):
        # Scenario 1: named ID, unique, non-nullable
        columns_1 = [
            {"name": "employee_id", "unique": True, "nullable": False, "semantic_type": "employee_id"},
            {"name": "first_name", "unique": False, "nullable": True, "semantic_type": "first_name"}
        ]
        pk_1 = discover_primary_key("Employee", columns_1)
        self.assertIsNotNone(pk_1)
        self.assertEqual(pk_1["name"], "employee_id")
        self.assertGreaterEqual(pk_1["confidence"], 0.8)

        # Scenario 2: fallback to highest-scoring named "id"
        columns_2 = [
            {"name": "id", "unique": False, "nullable": True, "semantic_type": "integer"},
            {"name": "name", "unique": False, "nullable": True, "semantic_type": "string"}
        ]
        pk_2 = discover_primary_key("Customer", columns_2)
        self.assertIsNotNone(pk_2)
        self.assertEqual(pk_2["name"], "id")

    def test_relationship_and_cardinality(self):
        # Set up a mock blueprint
        blueprint = {
            "blueprint_id": "bp-999",
            "filename": "retail.xlsx",
            "sheets": [
                {
                    "sheet_name": "Customer",
                    "is_empty": False,
                    "columns": [
                        {"name": "customer_id", "unique": True, "nullable": False, "semantic_type": "customer_id"},
                        {"name": "customer_name", "unique": False, "nullable": True, "semantic_type": "full_name"}
                    ]
                },
                {
                    "sheet_name": "Order",
                    "is_empty": False,
                    "columns": [
                        {"name": "order_id", "unique": True, "nullable": False, "semantic_type": "order_id"},
                        {"name": "customer_id", "unique": False, "nullable": False, "semantic_type": "customer_id"}
                    ]
                },
                {
                    "sheet_name": "Profile",
                    "is_empty": False,
                    "columns": [
                        {"name": "customer_id", "unique": True, "nullable": False, "semantic_type": "customer_id"},
                        {"name": "loyalty_score", "unique": False, "nullable": True, "semantic_type": "integer"}
                    ]
                }
            ]
        }

        graph = discover_relationships(blueprint)
        relationships = graph["relationships"]

        # Expect relationships containing:
        # 1. Customer -> Order (customer_id -> customer_id), cardinality 1:M (since customer_id in Order is unique=False)
        # 2. Customer -> Profile (customer_id -> customer_id), cardinality 1:1 (since customer_id in Profile is unique=True)
        self.assertTrue(len(relationships) >= 2)
        
        rel_order = [r for r in relationships if r["parent"] == "Customer" and r["child"] == "Order"][0]
        rel_profile = [r for r in relationships if r["parent"] == "Customer" and r["child"] == "Profile"][0]

        self.assertEqual(rel_order["pk"], "customer_id")
        self.assertEqual(rel_order["fk"], "customer_id")
        self.assertEqual(rel_order["cardinality"], "1:M")

        self.assertEqual(rel_profile["pk"], "customer_id")
        self.assertEqual(rel_profile["fk"], "customer_id")
        self.assertEqual(rel_profile["cardinality"], "1:1")

    def test_relationship_manager_crud(self):
        graph_data = {
            "source_blueprint_id": "bp-111",
            "filename": "mock.csv",
            "relationships": [
                {
                    "parent": "Customer",
                    "child": "Order",
                    "pk": "customer_id",
                    "fk": "customer_id",
                    "cardinality": "1:M",
                    "confidence": 0.81
                }
            ]
        }

        graph_id = self.manager.save_graph(graph_data)
        self.assertIsNotNone(graph_id)

        # Load
        loaded = self.manager.get_graph(graph_id)
        self.assertEqual(loaded["filename"], "mock.csv")
        self.assertEqual(len(loaded["relationships"]), 1)

        # List
        lst = self.manager.list_graphs()
        self.assertEqual(len(lst), 1)
        self.assertEqual(lst[0]["graph_id"], graph_id)

        # Delete
        success = self.manager.delete_graph(graph_id)
        self.assertTrue(success)
        self.assertIsNone(self.manager.get_graph(graph_id))


if __name__ == "__main__":
    unittest.main()
