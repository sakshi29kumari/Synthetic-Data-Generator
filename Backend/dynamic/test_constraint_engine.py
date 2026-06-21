import unittest
import os
import shutil
import tempfile
import json
from dynamic.constraint_engine import (
    Constraint,
    ConstraintManager,
    resolve_dataset_constraints,
    validate_and_resolve_range,
    validate_and_resolve_length,
    validate_and_resolve_regex,
    validate_and_resolve_nullable,
    validate_and_resolve_enum,
    validate_and_resolve_numeric,
    validate_and_resolve_date,
    validate_and_resolve_boolean
)

class TestConstraintEngine(unittest.TestCase):
    
    def test_range_constraint(self):
        # Hard constraint range clamps values
        success, resolved, msg = validate_and_resolve_range(150, {"min": 10, "max": 100}, "hard")
        self.assertFalse(success)
        self.assertEqual(resolved, 100)

        success, resolved, msg = validate_and_resolve_range(5, {"min": 10, "max": 100}, "hard")
        self.assertFalse(success)
        self.assertEqual(resolved, 10)

        # Soft range constraint warns but keeps value
        success, resolved, msg = validate_and_resolve_range(150, {"min": 10, "max": 100}, "soft")
        self.assertFalse(success)
        self.assertEqual(resolved, 150)

        # Compliant value passes
        success, resolved, msg = validate_and_resolve_range(50, {"min": 10, "max": 100}, "hard")
        self.assertTrue(success)
        self.assertEqual(resolved, 50)

    def test_length_constraint(self):
        # Hard constraint truncates
        success, resolved, msg = validate_and_resolve_length("Hello World", {"max_length": 5}, "hard")
        self.assertFalse(success)
        self.assertEqual(resolved, "Hello")

        # Hard constraint pads
        success, resolved, msg = validate_and_resolve_length("Hi", {"min_length": 5}, "hard")
        self.assertFalse(success)
        self.assertEqual(resolved, "HiXXX")

    def test_nullable_constraint(self):
        # Null in non-nullable replaces with default
        success, resolved, msg = validate_and_resolve_nullable(None, {"nullable": False, "default_value": "Active"}, "hard")
        self.assertFalse(success)
        self.assertEqual(resolved, "Active")

        success, resolved, msg = validate_and_resolve_nullable("None", {"nullable": False}, "hard")
        self.assertFalse(success)
        self.assertEqual(resolved, "N/A")

    def test_enum_constraint(self):
        # Hard enum constraint coerces to first allowed value
        success, resolved, msg = validate_and_resolve_enum("InvalidValue", {"allowed_values": ["A", "B", "C"]}, "hard")
        self.assertFalse(success)
        self.assertEqual(resolved, "A")

    def test_numeric_coercion(self):
        success, resolved, msg = validate_and_resolve_numeric("123.45", {"float": True}, "hard")
        self.assertTrue(success)
        self.assertEqual(resolved, 123.45)

        success, resolved, msg = validate_and_resolve_numeric("ABC", {"float": False}, "hard")
        self.assertFalse(success)
        self.assertEqual(resolved, 0)

    def test_date_coercion(self):
        # Check standard date formats and fallback on error
        success, resolved, msg = validate_and_resolve_date("2026-06-15", {}, "hard")
        self.assertTrue(success)
        self.assertEqual(resolved, "2026-06-15")

        success, resolved, msg = validate_and_resolve_date("not-a-date", {}, "hard")
        self.assertFalse(success)
        self.assertIsNotNone(resolved)

    def test_boolean_coercion(self):
        success, resolved, msg = validate_and_resolve_boolean("yes", {}, "hard")
        self.assertTrue(success)
        self.assertTrue(resolved)

        success, resolved, msg = validate_and_resolve_boolean("no", {}, "hard")
        self.assertTrue(success)
        self.assertFalse(resolved)

    def test_uniqueness_resolution(self):
        # Mock dataset with duplicate records
        dataset = {
            "dataset": {
                "Users": [
                    {"user_id": "U1001", "name": "Alice"},
                    {"user_id": "U1001", "name": "Bob"},
                    {"user_id": "U1001", "name": "Charlie"}
                ]
            }
        }
        
        blueprint = {
            "sheets": [
                {
                    "sheet_name": "Users",
                    "columns": [
                        {
                            "name": "user_id",
                            "datatype": "string",
                            "unique": True,
                            "constraints": {}
                        }
                    ]
                }
            ]
        }
        
        res = resolve_dataset_constraints(dataset, blueprint)
        resolved_rows = res["dataset"]["Users"]
        
        # Verify unique resolving
        self.assertEqual(resolved_rows[0]["user_id"], "U1001")
        self.assertEqual(resolved_rows[1]["user_id"], "U1001_1")
        self.assertEqual(resolved_rows[2]["user_id"], "U1001_2")
        self.assertEqual(len(res["logs"]), 2)

    def test_custom_constraints_manager(self):
        temp_dir = tempfile.mkdtemp()
        try:
            manager = ConstraintManager(storage_dir=temp_dir)
            custom_list = [
                {"sheet": "Users", "column": "name", "constraint_type": "length", "parameters": {"max_length": 10}, "severity": "hard"}
            ]
            
            manager.save_constraints("bp_test_123", custom_list)
            loaded = manager.get_constraints("bp_test_123")
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0]["column"], "name")
            
            manager.delete_constraints("bp_test_123")
            self.assertEqual(len(manager.get_constraints("bp_test_123")), 0)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
