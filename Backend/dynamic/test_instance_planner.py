"""
Unit tests for Universal Instance Planning Engine — Phase 7
"""

import unittest
import os
import shutil
import tempfile
from dynamic.instance_planner import (
    allocate_records,
    generate_instance_plan,
    InstancePlanningManager
)

class TestInstancePlanner(unittest.TestCase):

    def setUp(self):
        # Temp directory for manager tests
        self.test_dir = tempfile.mkdtemp()
        self.manager = InstancePlanningManager(storage_dir=self.test_dir)

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_allocate_records(self):
        parent_ids = ["Customer_0", "Customer_1", "Customer_2"]
        
        # 1. Uniform
        mapping_uniform = allocate_records("Order", 6, "Customer", parent_ids, "Uniform")
        self.assertEqual(len(mapping_uniform), 6)
        self.assertEqual(mapping_uniform["Order_0"], "Customer_0")
        self.assertEqual(mapping_uniform["Order_1"], "Customer_1")
        self.assertEqual(mapping_uniform["Order_2"], "Customer_2")
        self.assertEqual(mapping_uniform["Order_3"], "Customer_0")

        # 2. Random
        mapping_random = allocate_records("Order", 6, "Customer", parent_ids, "Random")
        self.assertEqual(len(mapping_random), 6)
        for i in range(6):
            self.assertIn(mapping_random[f"Order_{i}"], parent_ids)

    def test_instance_plan_generator(self):
        data_model = {
            "model_id": "model-abc",
            "filename": "mock.xlsx",
            "entities": {
                "Customer": {
                    "entity_name": "Customer",
                    "estimated_count": 3,
                    "dependencies": []
                },
                "Order": {
                    "entity_name": "Order",
                    "estimated_count": 6,
                    "dependencies": ["Customer"]
                }
            }
        }

        plan = generate_instance_plan(data_model, "Uniform")
        self.assertEqual(plan["source_model_id"], "model-abc")
        
        entities = plan["entities"]
        self.assertEqual(entities["Customer"]["planned_records"], 3)
        self.assertEqual(len(entities["Customer"]["instances"]), 3)
        self.assertEqual(entities["Customer"]["instances"][0]["id"], "Customer_0")
        self.assertEqual(entities["Customer"]["instances"][0]["parents"], {})

        self.assertEqual(entities["Order"]["planned_records"], 6)
        self.assertEqual(len(entities["Order"]["instances"]), 6)
        self.assertEqual(entities["Order"]["instances"][0]["id"], "Order_0")
        self.assertEqual(entities["Order"]["instances"][0]["parents"]["Customer"], "Customer_0")
        self.assertEqual(entities["Order"]["instances"][1]["parents"]["Customer"], "Customer_1")
        self.assertEqual(entities["Order"]["instances"][3]["parents"]["Customer"], "Customer_0")

    def test_instance_planning_manager_crud(self):
        plan_data = {
            "source_model_id": "model-123",
            "filename": "mock.csv",
            "strategy": "Uniform",
            "entities": {
                "Customer": {
                    "entity": "Customer",
                    "planned_records": 10,
                    "instances": []
                }
            }
        }

        plan_id = self.manager.save_plan(plan_data)
        self.assertIsNotNone(plan_id)

        # Load
        loaded = self.manager.get_plan(plan_id)
        self.assertEqual(loaded["filename"], "mock.csv")
        self.assertEqual(loaded["strategy"], "Uniform")

        # List
        lst = self.manager.list_plans()
        self.assertEqual(len(lst), 1)
        self.assertEqual(lst[0]["plan_id"], plan_id)

        # Delete
        success = self.manager.delete_plan(plan_id)
        self.assertTrue(success)
        self.assertIsNone(self.manager.get_plan(plan_id))


if __name__ == "__main__":
    unittest.main()
