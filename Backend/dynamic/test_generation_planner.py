"""
Unit tests for Universal Generation Planning Engine — Phase 4
"""

import unittest
import os
import shutil
import tempfile
from dynamic.generation_planner import (
    classify_column_type,
    resolve_dependencies,
    generate_sheet_plan,
    generate_plan,
    PlanningManager
)

class TestGenerationPlanner(unittest.TestCase):

    def setUp(self):
        # Create temp directory for planning manager tests
        self.test_dir = tempfile.mkdtemp()
        self.manager = PlanningManager(storage_dir=self.test_dir)

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_classification(self):
        # Independent semantics
        self.assertEqual(classify_column_type("EMP_ID", "employee_id", []), "Independent")
        self.assertEqual(classify_column_type("EMAIL", "email", []), "Independent")
        self.assertEqual(classify_column_type("custom_phone", "string", []), "Independent")
        
        # Dependent semantics
        self.assertEqual(classify_column_type("AGE", "age", []), "Dependent")
        self.assertEqual(classify_column_type("TOTAL", "total", []), "Dependent")
        self.assertEqual(classify_column_type("net_amount", "float", []), "Dependent")
        self.assertEqual(classify_column_type("some_col", "string", ["EMP_ID"]), "Dependent")

    def test_dependency_resolution(self):
        columns = [
            {
                "name": "TOTAL",
                "generator": "currency_generator",
                "constraints": {"depends_on": ["PRICE", "DISCOUNT"]}
            },
            {
                "name": "PRICE",
                "generator": "currency_generator"
            },
            {
                "name": "DISCOUNT",
                "generator": "float_generator"
            },
            {
                "name": "DOB",
                "generator": "date_generator",
                "dependencies": [{"target": "AGE", "rule": "CALCULATE_AGE"}]
            },
            {
                "name": "AGE",
                "generator": "integer_generator"
            }
        ]

        deps = resolve_dependencies(columns)
        self.assertIn("PRICE", deps["TOTAL"])
        self.assertIn("DISCOUNT", deps["TOTAL"])
        self.assertIn("DOB", deps["AGE"])

    def test_topological_sorting_and_steps(self):
        columns = [
            {"name": "TOTAL", "generator": "currency_generator", "depends_on": ["PRICE", "DISCOUNT"]},
            {"name": "PRICE", "generator": "currency_generator"},
            {"name": "DISCOUNT", "generator": "float_generator"},
            {"name": "EMP_ID", "generator": "employee_id_generator"}
        ]

        sheet_plan = generate_sheet_plan("Sales", columns)
        
        # We expect PRICE, DISCOUNT, EMP_ID to be in Step 1 (no dependencies)
        # TOTAL should be in Step 2 (depends on PRICE and DISCOUNT)
        step_1_cols = [s["column"] for s in sheet_plan if s["step"] == 1]
        step_2_cols = [s["column"] for s in sheet_plan if s["step"] == 2]

        self.assertEqual(sorted(step_1_cols), ["DISCOUNT", "EMP_ID", "PRICE"])
        self.assertEqual(step_2_cols, ["TOTAL"])

        # Check priorities (priority = 1 for step 1, priority = 2 for step 2)
        for s in sheet_plan:
            if s["column"] in ["DISCOUNT", "EMP_ID", "PRICE"]:
                self.assertEqual(s["priority"], 1)
            else:
                self.assertEqual(s["priority"], 2)

    def test_circular_dependency_fallback(self):
        # A depends on B, B depends on A
        columns = [
            {"name": "A", "generator": "string_generator", "depends_on": ["B"]},
            {"name": "B", "generator": "string_generator", "depends_on": ["A"]}
        ]

        sheet_plan = generate_sheet_plan("Loop", columns)
        self.assertEqual(len(sheet_plan), 2)
        # Verify both got steps assigned and planned deterministically despite loop
        col_names = [s["column"] for s in sheet_plan]
        self.assertIn("A", col_names)
        self.assertIn("B", col_names)

    def test_planning_manager_crud(self):
        blueprint = {
            "blueprint_id": "test-blueprint-123",
            "filename": "mock.csv",
            "file_type": "csv",
            "sheets": [
                {
                    "sheet_name": "mock",
                    "is_empty": False,
                    "columns": [
                        {"name": "EMP_ID", "generator": "employee_id_generator"},
                        {"name": "EMAIL", "generator": "email_generator"}
                    ]
                }
            ]
        }

        plan = generate_plan(blueprint)
        plan_id = self.manager.save_plan(plan)
        
        self.assertIsNotNone(plan_id)
        
        # Load
        loaded = self.manager.get_plan(plan_id)
        self.assertEqual(loaded["filename"], "mock.csv")
        self.assertEqual(len(loaded["sheets"]), 1)
        self.assertEqual(len(loaded["sheets"][0]["plan"]), 2)

        # List
        plans_list = self.manager.list_plans()
        self.assertEqual(len(plans_list), 1)
        self.assertEqual(plans_list[0]["plan_id"], plan_id)

        # Delete
        success = self.manager.delete_plan(plan_id)
        self.assertTrue(success)
        self.assertIsNone(self.manager.get_plan(plan_id))


if __name__ == "__main__":
    unittest.main()
