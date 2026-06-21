import unittest
from dynamic.schema_parser import parse_schema
from models.dynamic_schema import DynamicRequest, FieldSchema, CustomFormula

class TestSchemaNormalization(unittest.TestCase):
    def test_schema_field_and_datatype_normalization(self):
        request = DynamicRequest(
            num_records=10,
            fields=[
                FieldSchema(name="Employee ID", type="INT"),
                FieldSchema(name="First-Name", type="VARCHAR"),
                FieldSchema(name="Daily Rate", type="Decimal"),
                FieldSchema(name="Hire Date", type="TIMESTAMP"),
                FieldSchema(name="Active Status", type="BOOL"),
                FieldSchema(name="Custom Code", type="unknown")
            ]
        )
        result = parse_schema(request)
        fields_map = {f["name"]: f for f in result["fields"]}

        # Verify normalized names
        self.assertIn("employee_id", fields_map)
        self.assertIn("first_name", fields_map)
        self.assertIn("daily_rate", fields_map)
        self.assertIn("hire_date", fields_map)
        self.assertIn("active_status", fields_map)
        self.assertIn("custom_code", fields_map)

        # Verify normalized types
        self.assertEqual(fields_map["employee_id"]["type"], "integer")
        self.assertEqual(fields_map["first_name"]["type"], "string")
        self.assertEqual(fields_map["daily_rate"]["type"], "float")
        self.assertEqual(fields_map["hire_date"]["type"], "date")
        self.assertEqual(fields_map["active_status"]["type"], "boolean")
        self.assertEqual(fields_map["custom_code"]["type"], "string")

    def test_formula_expression_normalization(self):
        request = DynamicRequest(
            num_records=5,
            fields=[
                FieldSchema(name="Basic Salary", type="float"),
                FieldSchema(name="Bonus Rate", type="float"),
                FieldSchema(
                    name="Total Salary",
                    type="calculated",
                    formula="Basic Salary * (1 + Bonus Rate)",
                    depends_on="Basic Salary"
                )
            ],
            custom_formulas=[
                CustomFormula(
                    target_field="Bonus Flag",
                    expression="Total Salary > 5000",
                    field_type="bool"
                )
            ]
        )
        result = parse_schema(request)
        fields_map = {f["name"]: f for f in result["fields"]}

        # Verify Total Salary normalization
        total_salary_col = fields_map["total_salary"]
        self.assertEqual(total_salary_col["depends_on"], "basic_salary")
        self.assertEqual(total_salary_col["formula"], "basic_salary * (1 + bonus_rate)")

        # Verify custom formula normalization
        custom_form = result["custom_formulas"][0]
        self.assertEqual(custom_form["target_field"], "bonus_flag")
        self.assertEqual(custom_form["expression"], "total_salary > 5000")
        self.assertEqual(custom_form["field_type"], "boolean")

if __name__ == "__main__":
    unittest.main()
