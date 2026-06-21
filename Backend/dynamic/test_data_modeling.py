"""
Unit tests for Universal Data Modeling Engine — Phase 6
"""

import unittest
import os
import shutil
import tempfile
from dynamic.data_modeling import (
    build_data_model,
    DataModelManager,
    DistributionPlaceholder,
    EntityModel
)

class TestDataModeling(unittest.TestCase):

    def setUp(self):
        # Temp directory for manager tests
        self.test_dir = tempfile.mkdtemp()
        self.manager = DataModelManager(storage_dir=self.test_dir)

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_entity_model_and_distributions(self):
        dist = DistributionPlaceholder(type="Poisson", parameters={"mean": 3.0})
        self.assertEqual(dist.type, "Poisson")
        self.assertEqual(dist.parameters["mean"], 3.0)

        entity = EntityModel(
            entity_name="Customer",
            primary_key="customer_id",
            estimated_count=100,
            distribution=dist.to_dict()
        )
        self.assertEqual(entity.entity_name, "Customer")
        self.assertEqual(entity.primary_key, "customer_id")
        self.assertEqual(entity.estimated_count, 100)

    def test_data_model_builder_hierarchy(self):
        # Blueprint with Customer and Order sheets
        blueprint = {
            "blueprint_id": "bp-model-123",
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
                }
            ]
        }

        # Mock relationship graph
        graph = {
            "source_blueprint_id": "bp-model-123",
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

        model = build_data_model(blueprint, plan=None, graph=graph)
        
        # Verify relationship count and mapping
        self.assertEqual(len(model["relationships"]), 1)
        self.assertIn("Customer", model["parent_child_mappings"])
        self.assertIn("Order", model["parent_child_mappings"]["Customer"])

        # Check estimated counts: Customer is parent (100 rows), Order is child (100 * 3 = 300 rows)
        entities = model["entities"]
        self.assertEqual(entities["Customer"]["estimated_count"], 100)
        self.assertEqual(entities["Order"]["estimated_count"], 300)
        self.assertEqual(entities["Order"]["distribution"]["type"], "Poisson")

    def test_data_model_manager_crud(self):
        model_data = {
            "source_blueprint_id": "bp-model-123",
            "filename": "mock.csv",
            "entities": {
                "Customer": {
                    "entity_name": "Customer",
                    "primary_key": "customer_id",
                    "estimated_count": 100
                }
            }
        }

        model_id = self.manager.save_model(model_data)
        self.assertIsNotNone(model_id)

        # Load
        loaded = self.manager.get_model(model_id)
        self.assertEqual(loaded["filename"], "mock.csv")
        self.assertIn("Customer", loaded["entities"])

        # List
        lst = self.manager.list_models()
        self.assertEqual(len(lst), 1)
        self.assertEqual(lst[0]["model_id"], model_id)

        # Delete
        success = self.manager.delete_model(model_id)
        self.assertTrue(success)
        self.assertIsNone(self.manager.get_model(model_id))


if __name__ == "__main__":
    unittest.main()
