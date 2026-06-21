"""
Unit tests for Universal Blueprint Generator — Phase 3

Tests cover:
- Generator mapping correctness for all semantic types
- Pattern template assignment for ID columns
- Uniqueness / nullable inference
- Default value assignment
- Dependency placeholder population
- Constraint consolidation
- Full end-to-end enriched schema → blueprint output
- BlueprintManager save/load/list/delete cycle
"""

import unittest
import os
import json
import shutil
import tempfile

from dynamic.blueprint_generator import (
    GENERATOR_MAPPING,
    PATTERN_TEMPLATES,
    UNIQUENESS_RULES,
    NON_NULLABLE_TYPES,
    DEFAULT_VALUES,
    DEPENDENCY_PLACEHOLDERS,
    BlueprintColumn,
    generate_column_blueprint,
    generate_blueprint,
    BlueprintManager,
)


class TestGeneratorMapping(unittest.TestCase):
    """Verify that all semantic types map to the correct generator."""

    def test_identifier_generators(self):
        self.assertEqual(GENERATOR_MAPPING["employee_id"], "employee_id_generator")
        self.assertEqual(GENERATOR_MAPPING["patient_id"], "patient_id_generator")
        self.assertEqual(GENERATOR_MAPPING["customer_id"], "customer_id_generator")
        self.assertEqual(GENERATOR_MAPPING["order_id"], "order_id_generator")
        self.assertEqual(GENERATOR_MAPPING["account_number"], "account_number_generator")

    def test_contact_generators(self):
        self.assertEqual(GENERATOR_MAPPING["email"], "email_generator")
        self.assertEqual(GENERATOR_MAPPING["phone"], "phone_generator")
        self.assertEqual(GENERATOR_MAPPING["address"], "address_generator")

    def test_person_generators(self):
        self.assertEqual(GENERATOR_MAPPING["first_name"], "first_name_generator")
        self.assertEqual(GENERATOR_MAPPING["last_name"], "last_name_generator")
        self.assertEqual(GENERATOR_MAPPING["full_name"], "name_generator")

    def test_date_generators(self):
        for date_type in ["dob", "admission_date", "discharge_date", "order_date", "joining_date", "start_date", "end_date"]:
            self.assertEqual(GENERATOR_MAPPING[date_type], "date_generator", f"Failed for {date_type}")

    def test_financial_generators(self):
        for fin_type in ["salary", "balance", "amount", "premium", "tax"]:
            self.assertEqual(GENERATOR_MAPPING[fin_type], "currency_generator", f"Failed for {fin_type}")

    def test_boolean_generators(self):
        for bool_type in ["active", "deleted", "verified"]:
            self.assertEqual(GENERATOR_MAPPING[bool_type], "boolean_generator", f"Failed for {bool_type}")

    def test_generic_fallbacks(self):
        self.assertEqual(GENERATOR_MAPPING["integer"], "integer_generator")
        self.assertEqual(GENERATOR_MAPPING["float"], "float_generator")
        self.assertEqual(GENERATOR_MAPPING["string"], "string_generator")


class TestPatternTemplates(unittest.TestCase):
    """Verify ID pattern assignment."""

    def test_employee_id_pattern(self):
        pt = PATTERN_TEMPLATES["employee_id"]
        self.assertEqual(pt["prefix"], "EMP")
        self.assertEqual(pt["pattern"], "EMP{seq:6}")
        self.assertIn("EMP", pt["regex"])

    def test_all_id_types_have_patterns(self):
        for id_type in ["employee_id", "patient_id", "customer_id", "order_id", "account_number"]:
            self.assertIn(id_type, PATTERN_TEMPLATES, f"Missing pattern for {id_type}")
            self.assertIn("pattern", PATTERN_TEMPLATES[id_type])
            self.assertIn("regex", PATTERN_TEMPLATES[id_type])


class TestColumnBlueprint(unittest.TestCase):
    """Verify generate_column_blueprint() logic."""

    def test_employee_id_column(self):
        col = {
            "name": "EMP_ID",
            "datatype": "string",
            "semantic_type": "employee_id",
            "generator_hint": "pattern",
            "confidence": 0.95,
            "sample_values": ["EMP001", "EMP002"],
            "constraints": {"nullable": False, "unique": True}
        }
        bp = generate_column_blueprint(col)
        self.assertEqual(bp.name, "EMP_ID")
        self.assertEqual(bp.semantic_type, "employee_id")
        self.assertEqual(bp.generator, "employee_id_generator")
        self.assertTrue(bp.unique)
        self.assertFalse(bp.nullable)
        self.assertEqual(bp.pattern, "EMP{seq:6}")
        self.assertIsNotNone(bp.constraints["regex"])

    def test_email_column(self):
        col = {
            "name": "EMAIL",
            "datatype": "string",
            "semantic_type": "email",
            "generator_hint": "email",
            "confidence": 0.95,
            "sample_values": ["a@b.com"],
            "constraints": {"nullable": True, "unique": True}
        }
        bp = generate_column_blueprint(col)
        self.assertEqual(bp.generator, "email_generator")
        self.assertTrue(bp.unique)  # email is in UNIQUENESS_RULES
        self.assertIsNone(bp.pattern)  # email has no pattern template

    def test_salary_column_with_constraints(self):
        col = {
            "name": "SALARY",
            "datatype": "float",
            "semantic_type": "salary",
            "generator_hint": "float",
            "confidence": 0.90,
            "sample_values": [50000.0, 75000.0],
            "constraints": {"nullable": True, "unique": False, "min": 30000, "max": 200000}
        }
        bp = generate_column_blueprint(col)
        self.assertEqual(bp.generator, "currency_generator")
        self.assertFalse(bp.unique)
        self.assertTrue(bp.nullable)
        self.assertEqual(bp.constraints["min"], 30000)
        self.assertEqual(bp.constraints["max"], 200000)

    def test_dob_has_dependencies(self):
        col = {
            "name": "DOB",
            "datatype": "date",
            "semantic_type": "dob",
            "generator_hint": "date",
            "confidence": 0.95,
            "sample_values": ["1990-01-15"],
            "constraints": {"nullable": True, "unique": False}
        }
        bp = generate_column_blueprint(col)
        self.assertEqual(bp.generator, "date_generator")
        self.assertTrue(len(bp.dependencies) > 0)
        self.assertEqual(bp.dependencies[0]["target"], "age")

    def test_active_has_default_value(self):
        col = {
            "name": "IS_ACTIVE",
            "datatype": "boolean",
            "semantic_type": "active",
            "generator_hint": "boolean",
            "confidence": 0.90,
            "sample_values": [True, False],
            "constraints": {"nullable": True, "unique": False}
        }
        bp = generate_column_blueprint(col)
        self.assertEqual(bp.default_value, True)
        self.assertEqual(bp.generator, "boolean_generator")

    def test_unknown_semantic_type_fallback(self):
        col = {
            "name": "MOISTURE_LEVEL",
            "datatype": "float",
            "semantic_type": "float",
            "generator_hint": "float",
            "confidence": 0.50,
            "sample_values": [0.55, 0.72],
            "constraints": {"nullable": True, "unique": False}
        }
        bp = generate_column_blueprint(col)
        self.assertEqual(bp.generator, "float_generator")
        self.assertFalse(bp.unique)
        self.assertTrue(bp.nullable)
        self.assertIsNone(bp.pattern)

    def test_category_constraint_preserved(self):
        col = {
            "name": "STATUS",
            "datatype": "string",
            "semantic_type": "status",
            "generator_hint": "string",
            "confidence": 0.85,
            "sample_values": ["active", "inactive"],
            "constraints": {"nullable": False, "unique": False, "categories": ["active", "inactive", "pending"]}
        }
        bp = generate_column_blueprint(col)
        self.assertEqual(bp.constraints["allowed_values"], ["active", "inactive", "pending"])


class TestGenerateBlueprint(unittest.TestCase):
    """Verify end-to-end enriched schema → blueprint generation."""

    def test_full_schema_to_blueprint(self):
        enriched_schema = {
            "filename": "employees.xlsx",
            "file_type": "excel",
            "schema_id": "test-schema-001",
            "sheets": [
                {
                    "sheet_name": "Employees",
                    "is_empty": False,
                    "columns": [
                        {
                            "name": "EMP_ID", "datatype": "string",
                            "semantic_type": "employee_id", "generator_hint": "pattern",
                            "confidence": 0.95, "sample_values": ["EMP001"],
                            "constraints": {"nullable": False, "unique": True}
                        },
                        {
                            "name": "NAME", "datatype": "string",
                            "semantic_type": "full_name", "generator_hint": "name",
                            "confidence": 0.90, "sample_values": ["John Doe"],
                            "constraints": {"nullable": False, "unique": False}
                        },
                        {
                            "name": "EMAIL", "datatype": "string",
                            "semantic_type": "email", "generator_hint": "email",
                            "confidence": 0.95, "sample_values": ["john@example.com"],
                            "constraints": {"nullable": True, "unique": True}
                        },
                    ]
                },
                {
                    "sheet_name": "EmptySheet",
                    "is_empty": True,
                    "columns": []
                }
            ]
        }
        blueprint = generate_blueprint(enriched_schema)
        self.assertEqual(blueprint["source_schema_id"], "test-schema-001")
        self.assertEqual(blueprint["filename"], "employees.xlsx")
        self.assertEqual(len(blueprint["sheets"]), 2)

        # Non-empty sheet
        emp_sheet = blueprint["sheets"][0]
        self.assertFalse(emp_sheet["is_empty"])
        self.assertEqual(len(emp_sheet["columns"]), 3)

        emp_id_bp = emp_sheet["columns"][0]
        self.assertEqual(emp_id_bp["generator"], "employee_id_generator")
        self.assertTrue(emp_id_bp["unique"])
        self.assertFalse(emp_id_bp["nullable"])
        self.assertEqual(emp_id_bp["pattern"], "EMP{seq:6}")

        email_bp = emp_sheet["columns"][2]
        self.assertEqual(email_bp["generator"], "email_generator")
        self.assertTrue(email_bp["unique"])

        # Empty sheet
        empty_sheet = blueprint["sheets"][1]
        self.assertTrue(empty_sheet["is_empty"])
        self.assertEqual(len(empty_sheet["columns"]), 0)

    def test_invalid_schema_raises(self):
        with self.assertRaises(ValueError):
            generate_blueprint({})
        with self.assertRaises(ValueError):
            generate_blueprint(None)


class TestBlueprintManager(unittest.TestCase):
    """Verify BlueprintManager persistence operations."""

    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.manager = BlueprintManager(storage_dir=self.test_dir)

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_save_and_get(self):
        blueprint = {"filename": "test.csv", "sheets": []}
        bp_id = self.manager.save_blueprint(blueprint)
        self.assertIsNotNone(bp_id)

        loaded = self.manager.get_blueprint(bp_id)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["filename"], "test.csv")
        self.assertEqual(loaded["blueprint_id"], bp_id)

    def test_list_blueprints(self):
        self.manager.save_blueprint({"filename": "a.csv", "sheets": []})
        self.manager.save_blueprint({"filename": "b.xlsx", "sheets": [{}]})
        listing = self.manager.list_blueprints()
        self.assertEqual(len(listing), 2)
        filenames = {item["filename"] for item in listing}
        self.assertIn("a.csv", filenames)
        self.assertIn("b.xlsx", filenames)

    def test_delete_blueprint(self):
        bp_id = self.manager.save_blueprint({"filename": "delete_me.csv", "sheets": []})
        self.assertTrue(self.manager.delete_blueprint(bp_id))
        self.assertIsNone(self.manager.get_blueprint(bp_id))
        self.assertFalse(self.manager.delete_blueprint("nonexistent"))

    def test_reload_blueprint(self):
        blueprint = {"filename": "reload.csv", "sheets": []}
        bp_id = self.manager.save_blueprint(blueprint)

        # Clear cache manually
        self.manager._cache.clear()
        self.assertIsNone(self.manager.get_blueprint(bp_id))

        # Reload from disk
        reloaded = self.manager.reload_blueprint(bp_id)
        self.assertIsNotNone(reloaded)
        self.assertEqual(reloaded["filename"], "reload.csv")
        self.assertEqual(self.manager.get_blueprint(bp_id)["filename"], "reload.csv")

    def test_persistence_on_disk(self):
        bp_id = self.manager.save_blueprint({"filename": "disk.json", "sheets": []})
        file_path = os.path.join(self.test_dir, f"{bp_id}.json")
        self.assertTrue(os.path.exists(file_path))
        with open(file_path, "r") as f:
            data = json.load(f)
        self.assertEqual(data["filename"], "disk.json")


if __name__ == "__main__":
    unittest.main()
