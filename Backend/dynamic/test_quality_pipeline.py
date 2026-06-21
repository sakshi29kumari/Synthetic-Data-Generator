import unittest
import os
import shutil
import tempfile
from dynamic.quality_pipeline import (
    DataQualityValidator,
    RecordRepairEngine,
    DataQualityPipeline,
    QualityManager,
    SimpleComparisonRule
)

class TestQualityPipeline(unittest.TestCase):

    def setUp(self):
        # Sample mock database dataset
        self.dataset = {
            "dataset": {
                "Customer": [
                    {"customer_id": "CUS1", "name": "Alice", "age": 30},
                    {"customer_id": "CUS2", "name": "Bob", "age": 17} # violating rule age >= 18
                ],
                "Order": [
                    {"order_id": "ORD1", "customer_id": "CUS1", "amount": 150.0},
                    {"order_id": "ORD2", "customer_id": "CUS_ORPHAN", "amount": 250.0} # referential violation
                ]
            }
        }

        self.blueprint = {
            "sheets": [
                {
                    "sheet_name": "Customer",
                    "columns": [
                        {"name": "customer_id", "datatype": "string", "unique": True},
                        {"name": "name", "datatype": "string"},
                        {"name": "age", "datatype": "integer", "constraints": {"min": 0}}
                    ]
                },
                {
                    "sheet_name": "Order",
                    "columns": [
                        {"name": "order_id", "datatype": "string", "unique": True},
                        {"name": "customer_id", "datatype": "string"},
                        {"name": "amount", "datatype": "float", "constraints": {"min": 0}}
                    ]
                }
            ]
        }

    def test_business_rule_evaluation(self):
        rule = SimpleComparisonRule("age > 18")
        self.assertTrue(rule.evaluate({"age": 25}))
        self.assertFalse(rule.evaluate({"age": 12}))

    def test_validator_detects_violations(self):
        validator = DataQualityValidator()
        errors = validator.validate_dataset(self.dataset, self.blueprint)
        
        # Should detect CUS_ORPHAN relationship violation
        fk_errors = [e for e in errors if e["error_type"] == "relationship"]
        self.assertEqual(len(fk_errors), 1)
        self.assertEqual(fk_errors[0]["column"], "customer_id")
        self.assertEqual(fk_errors[0]["value"], "CUS_ORPHAN")

    def test_repair_engine_corrects_fk(self):
        validator = DataQualityValidator()
        repair_engine = RecordRepairEngine()
        
        errors = validator.validate_dataset(self.dataset, self.blueprint)
        repaired_tables, repairs_log = repair_engine.repair_violations(self.dataset, self.blueprint, errors)
        
        # Verify orphan FK mapped to a valid parent
        repaired_fk = repaired_tables["Order"][1]["customer_id"]
        self.assertIn(repaired_fk, ["CUS1", "CUS2"])
        
        # Verfiy log
        rep_logs = [r for r in repairs_log if r["error_type"] == "relationship"]
        self.assertEqual(len(rep_logs), 1)
        self.assertEqual(rep_logs[0]["status"], "Repaired")

    def test_pipeline_metrics(self):
        pipeline = DataQualityPipeline()
        custom_rules = ["age >= 18"]
        res = pipeline.run_pipeline(self.dataset, self.blueprint, custom_rules=custom_rules)
        
        metrics = res["metrics"]
        self.assertEqual(metrics["total_rows"], 4)
        self.assertIn("passed", metrics)
        self.assertIn("success_rate", metrics)

    def test_quality_manager_persistence(self):
        temp_dir = tempfile.mkdtemp()
        try:
            manager = QualityManager(storage_dir=temp_dir)
            report = {
                "metrics": {"total_rows": 10, "passed": 8, "failed": 2, "fixed": 1, "success_rate": 90.0},
                "validation_errors": []
            }
            
            report_id = manager.save_report(report)
            self.assertIsNotNone(report_id)
            
            loaded = manager.get_report(report_id)
            self.assertEqual(loaded["metrics"]["success_rate"], 90.0)
            
            self.assertEqual(len(manager.list_reports()), 1)
            
            manager.delete_report(report_id)
            self.assertEqual(len(manager.list_reports()), 0)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
