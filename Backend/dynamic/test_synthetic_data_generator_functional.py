import unittest
import os
import shutil
import tempfile
from dynamic.synthetic_data_generator import (
    generate_dataset_from_blueprints,
    DatasetManager,
)
from generator.dynamic_generator import (
    generate_dynamic_dataset,
)

class TestSyntheticAndDynamicGenerator(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.dataset_manager = DatasetManager(storage_dir=self.temp_dir)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_dataset_manager_crud(self):
        dataset_content = {
            "source_blueprint_id": "bp-123",
            "filename": "test_dataset.xlsx",
            "dataset": {
                "HCP": [{"hcp_id": "HCP001", "name": "Dr. Smith"}],
                "Rx": [{"rx_id": "RX001", "hcp_id": "HCP001"}]
            },
            "metadata": {"row_counts": {"HCP": 1, "Rx": 1}}
        }
        
        # Save
        dataset_id = self.dataset_manager.save_dataset(dataset_content)
        self.assertIsNotNone(dataset_id)
        
        # Get
        loaded = self.dataset_manager.get_dataset(dataset_id)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["filename"], "test_dataset.xlsx")
        self.assertEqual(len(loaded["dataset"]["HCP"]), 1)
        
        # List
        listing = self.dataset_manager.list_datasets()
        self.assertEqual(len(listing), 1)
        self.assertEqual(listing[0]["dataset_id"], dataset_id)
        
        # Delete
        success = self.dataset_manager.delete_dataset(dataset_id)
        self.assertTrue(success)
        self.assertIsNone(self.dataset_manager.get_dataset(dataset_id))

    def test_generate_dynamic_dataset(self):
        custom_schema = {
            "dataset_name": "TestDynamic",
            "tables": [
                {
                    "table_name": "Customer",
                    "row_count": 5,
                    "fields": [
                        {"name": "cust_id", "type": "pattern", "pattern_value": "CUST-{seq:3}", "seq_start": 100},
                        {"name": "name", "type": "faker", "faker_type": "name"},
                        {"name": "age", "type": "numeric", "distribution": "integer", "min_value": 20, "max_value": 60},
                        {"name": "is_active", "type": "category", "values": [True, False]},
                    ]
                },
                {
                    "table_name": "Order",
                    "row_count": 10,
                    "fields": [
                        {"name": "order_id", "type": "pattern", "pattern_value": "ORD-{seq:4}"},
                        {"name": "cust_id", "type": "foreign_key", "parent_table": "Customer", "parent_field": "cust_id"},
                        {"name": "price", "type": "numeric", "distribution": "uniform", "min_value": 10, "max_value": 100},
                        {"name": "qty", "type": "numeric", "distribution": "integer", "min_value": 1, "max_value": 5},
                        {"name": "total", "type": "calculated", "formula": "price * qty"},
                    ]
                }
            ]
        }
        
        dataset = generate_dynamic_dataset(custom_schema)
        self.assertIn("customer", dataset)
        self.assertIn("order", dataset)
        
        # Check rows count
        self.assertEqual(len(dataset["customer"]), 5)
        self.assertEqual(len(dataset["order"]), 10)
        
        # Check parent-to-child linkage
        customer_ids = {c["cust_id"] for c in dataset["customer"]}
        for o in dataset["order"]:
            self.assertIn(o["cust_id"], customer_ids)
            # Check calculated total
            self.assertAlmostEqual(o["total"], o["price"] * o["qty"], places=2)

    def test_generate_dataset_from_blueprints(self):
        blueprint = {
            "filename": "relational.xlsx",
            "sheets": [
                {
                    "sheet_name": "HCP",
                    "columns": [
                        {"name": "hcp_id", "generator": "id_generator", "pattern": "HCP-{seq:3}", "unique": True},
                        {"name": "first_name", "generator": "first_name_generator", "semantic_type": "first_name"},
                    ]
                },
                {
                    "sheet_name": "Rx",
                    "columns": [
                        {"name": "rx_id", "generator": "id_generator", "pattern": "RX-{seq:4}", "unique": True},
                        {"name": "hcp_id", "generator": "string_generator", "constraints": {"parent_table": "HCP", "parent_field": "hcp_id"}},
                        {"name": "nrx", "generator": "integer_generator", "constraints": {"min": 1, "max": 10}},
                    ]
                }
            ]
        }
        
        plan = {
            "sheets": [
                {
                    "sheet_name": "HCP",
                    "plan": [
                        {"column": "hcp_id", "step": 1},
                        {"column": "first_name", "step": 2},
                    ]
                },
                {
                    "sheet_name": "Rx",
                    "plan": [
                        {"column": "rx_id", "step": 1},
                        {"column": "hcp_id", "step": 2},
                        {"column": "nrx", "step": 3},
                    ]
                }
            ]
        }
        
        inst_plan = {
            "entities": {
                "HCP": {
                    "entity": "HCP",
                    "planned_records": 3,
                    "dependencies": [],
                    "instances": [
                        {"id": "HCP_0", "parents": {}},
                        {"id": "HCP_1", "parents": {}},
                        {"id": "HCP_2", "parents": {}},
                    ]
                },
                "Rx": {
                    "entity": "Rx",
                    "planned_records": 6,
                    "dependencies": ["HCP"],
                    "instances": [
                        {"id": "Rx_0", "parents": {"HCP": "HCP_0"}},
                        {"id": "Rx_1", "parents": {"HCP": "HCP_0"}},
                        {"id": "Rx_2", "parents": {"HCP": "HCP_1"}},
                        {"id": "Rx_3", "parents": {"HCP": "HCP_1"}},
                        {"id": "Rx_4", "parents": {"HCP": "HCP_2"}},
                        {"id": "Rx_5", "parents": {"HCP": "HCP_2"}},
                    ]
                }
            }
        }
        
        res = generate_dataset_from_blueprints(blueprint, plan, inst_plan)
        self.assertIn("HCP", res["dataset"])
        self.assertIn("Rx", res["dataset"])
        
        self.assertEqual(len(res["dataset"]["HCP"]), 3)
        self.assertEqual(len(res["dataset"]["Rx"]), 6)
        
        hcp_ids = {h["hcp_id"] for h in res["dataset"]["HCP"]}
        for r in res["dataset"]["Rx"]:
            self.assertIn(r["hcp_id"], hcp_ids)

    def test_dynamic_getattr_faker_resolution(self):
        # Blueprint with custom/new Faker methods to be dynamically resolved
        blueprint = {
            "filename": "faker_dynamic.xlsx",
            "sheets": [
                {
                    "sheet_name": "DynamicFaker",
                    "columns": [
                        {"name": "ssn_col", "generator": "ssn_generator", "semantic_type": "ssn"},
                        {"name": "job_col", "generator": "job_generator", "semantic_type": "job"},
                        {"name": "cc_col", "generator": "credit_card_number_generator", "semantic_type": "credit_card_number"}
                    ]
                }
            ]
        }
        plan = {
            "sheets": [
                {
                    "sheet_name": "DynamicFaker",
                    "plan": [
                        {"column": "ssn_col", "step": 1},
                        {"column": "job_col", "step": 2},
                        {"column": "cc_col", "step": 3}
                    ]
                }
            ]
        }
        inst_plan = {
            "entities": {
                "DynamicFaker": {
                    "entity": "DynamicFaker",
                    "planned_records": 5,
                    "dependencies": [],
                    "instances": [
                        {"id": "df_0", "parents": {}},
                        {"id": "df_1", "parents": {}},
                        {"id": "df_2", "parents": {}},
                        {"id": "df_3", "parents": {}},
                        {"id": "df_4", "parents": {}},
                    ]
                }
            }
        }
        res = generate_dataset_from_blueprints(blueprint, plan, inst_plan)
        dataset = res["dataset"]["DynamicFaker"]
        self.assertEqual(len(dataset), 5)
        
        for row in dataset:
            self.assertIsNotNone(row["ssn_col"])
            self.assertTrue(any(c.isdigit() for c in row["ssn_col"]))
            
            self.assertIsNotNone(row["job_col"])
            self.assertIsInstance(row["job_col"], str)
            self.assertTrue(len(row["job_col"]) > 0)
            
            self.assertIsNotNone(row["cc_col"])
            self.assertTrue(any(c.isdigit() for c in row["cc_col"]))

    def test_dynamic_id_prefixes(self):
        # We test that ID column names like patient_id, rx_id, doctor_id yield prefixes PAT, RX, DOC and NOT EMP
        blueprint = {
            "filename": "prefixes.xlsx",
            "sheets": [
                {
                    "sheet_name": "Prefixes",
                    "columns": [
                        {"name": "patient_id", "generator": "id_generator"},
                        {"name": "doctor_id", "generator": "id_generator"},
                        {"name": "rx_id", "generator": "id_generator"},
                        {"name": "id", "generator": "id_generator"}
                    ]
                }
            ]
        }
        plan = {
            "sheets": [
                {
                    "sheet_name": "Prefixes",
                    "plan": [
                        {"column": "patient_id", "step": 1},
                        {"column": "doctor_id", "step": 2},
                        {"column": "rx_id", "step": 3},
                        {"column": "id", "step": 4}
                    ]
                }
            ]
        }
        inst_plan = {
            "entities": {
                "Prefixes": {
                    "entity": "Prefixes",
                    "planned_records": 1,
                    "dependencies": [],
                    "instances": [{"id": "p_0", "parents": {}}]
                }
            }
        }
        res = generate_dataset_from_blueprints(blueprint, plan, inst_plan)
        row = res["dataset"]["Prefixes"][0]
        
        self.assertTrue(row["patient_id"].startswith("PAT"))
        self.assertTrue(row["doctor_id"].startswith("DOC"))
        self.assertTrue(row["rx_id"].startswith("RX"))
        self.assertTrue(row["id"].startswith("IDX") or row["id"].startswith("PRE"))

    def test_date_never_has_enum_category(self):
        # A date column that has categories constraint should still generate dates, not enums
        blueprint = {
            "filename": "dates.xlsx",
            "sheets": [
                {
                    "sheet_name": "Dates",
                    "columns": [
                        {
                            "name": "transaction_date",
                            "datatype": "date",
                            "generator": "date_generator",
                            "constraints": {
                                "allowed_values": ["Category A", "Category B"],
                                "start_date": "2022-01-01",
                                "end_date": "2022-01-05"
                            }
                        }
                    ]
                }
            ]
        }
        plan = {
            "sheets": [
                {
                    "sheet_name": "Dates",
                    "plan": [{"column": "transaction_date", "step": 1}]
                }
            ]
        }
        inst_plan = {
            "entities": {
                "Dates": {
                    "entity": "Dates",
                    "planned_records": 5,
                    "dependencies": [],
                    "instances": [
                        {"id": "d_0", "parents": {}},
                        {"id": "d_1", "parents": {}},
                        {"id": "d_2", "parents": {}},
                        {"id": "d_3", "parents": {}},
                        {"id": "d_4", "parents": {}},
                    ]
                }
            }
        }
        res = generate_dataset_from_blueprints(blueprint, plan, inst_plan)
        rows = res["dataset"]["Dates"]
        for r in rows:
            val = r["transaction_date"]
            # Validate it is a date between 2022-01-01 and 2022-01-05, and not "Category A" or "Category B"
            self.assertNotEqual(val, "Category A")
            self.assertNotEqual(val, "Category B")
            self.assertTrue(val.startswith("2022-01-"))

    def test_upgraded_column_intelligence_direct(self):
        from dynamic.column_intelligence import ColumnIntelligence
        ci = ColumnIntelligence()
        
        # Test enum parsing
        res = ci.analyze_row_metadata("status_col", "string", "1=Applied, 2=Shortlisted")
        self.assertTrue(res["is_enum"])
        self.assertEqual(res["allowed_values"], ["1", "2"])
        self.assertEqual(res["semantic_type"], "STATUS_ENUM")
        
        # Test pattern extraction
        res_pat = ci.analyze_row_metadata("code_col", "string", "Pattern like ABC-XXXXX")
        self.assertEqual(res_pat["pattern"], "ABC-XXXXX")
        self.assertEqual(res_pat["semantic_type"], "CODE_PATTERN")
        
        # Test dynamic strategy match
        res_doc = ci.analyze_row_metadata("physician_name", "string", "Holds doctor's name")
        self.assertEqual(res_doc["semantic_type"], "PERSON_NAME")

    def test_upgraded_synthetic_data_generator_direct(self):
        from dynamic.synthetic_data_generator import SyntheticDataGenerator
        sdg = SyntheticDataGenerator()
        
        # Test NPI Code generation
        npi_val = sdg.generate_value("npi_number", {"semantic_type": "SYSTEM_CODE"})
        self.assertEqual(len(npi_val), 10)
        self.assertTrue(npi_val.isdigit())
        
        # Test zip code generation
        zip_val = sdg.generate_value("zip_code", {"semantic_type": "SYSTEM_CODE"})
        self.assertTrue(len(zip_val) > 0)
        
        # Test pattern enforcement
        pat_val = sdg.generate_value("pat_col", {"semantic_type": "CODE_PATTERN", "pattern": "XYZ-XXXX"})
        self.assertTrue(pat_val.startswith("XYZ-"))
        self.assertEqual(len(pat_val), 8)

    def test_execute_zero_hardcode_pipeline(self):
        import pandas as pd
        from dynamic.orchestrator import execute_zero_hardcode_pipeline
        
        normalized_tables = {
            "doctor": pd.DataFrame([
                {"column_name": "doc_id", "data_type": "integer", "description": "Unique key"},
                {"column_name": "name", "data_type": "string", "description": "Doctor full name"},
                {"column_name": "specialty_code", "data_type": "string", "description": "CPT code / clinical specialty code"}
            ])
        }
        
        res = execute_zero_hardcode_pipeline(normalized_tables, num_rows=3)
        self.assertIn("doctor", res)
        df = res["doctor"]
        self.assertEqual(len(df), 3)
        self.assertTrue("doc_id" in df.columns)
        self.assertTrue("name" in df.columns)
        self.assertTrue("specialty_code" in df.columns)

    def test_fast_universal_intelligence_direct(self):
        from dynamic.column_intelligence import FastUniversalIntelligence
        analyzer = FastUniversalIntelligence()
        schema_rows = [
            {"column_name": "patient_name", "data_type": "string", "description": "Patient full name"},
            {"column_name": "email_address", "data_type": "string", "description": "Personal email address of client"}
        ]
        
        blueprint = analyzer.analyze_table_schema_batch("patient_table", schema_rows)
        self.assertIn("patient_name", blueprint)
        self.assertIn("email_address", blueprint)
        
        # Verify schema components structure
        self.assertIn("semantic_provider", blueprint["patient_name"])
        self.assertIn("dynamic_sample_pool", blueprint["patient_name"])
        self.assertIn("max_length", blueprint["patient_name"])


if __name__ == "__main__":
    unittest.main()
