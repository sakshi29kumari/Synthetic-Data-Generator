import unittest
import os
import json
import shutil
import tempfile
import pandas as pd
import numpy as np
from dynamic.schema_reader import (
    infer_column_datatype,
    extract_column_metadata,
    extract_tables_from_pdf_text,
    ExcelParser,
    CSVParser,
    JSONParser,
    PDFParser,
    ParserFactory,
    SchemaManager,
    UnsupportedFormatError,
    InvalidFileError
)

class TestSchemaReader(unittest.TestCase):

    def test_datatype_detection(self):
        # 1. Integer detection
        self.assertEqual(infer_column_datatype(pd.Series([1, 2, 3])), "integer")
        self.assertEqual(infer_column_datatype(pd.Series([1.0, 2.0, 3.0])), "integer")
        self.assertEqual(infer_column_datatype(pd.Series(["10", "20", "30"])), "integer")
        
        # 2. Float detection
        self.assertEqual(infer_column_datatype(pd.Series([1.1, 2.0, 3.5])), "float")
        self.assertEqual(infer_column_datatype(pd.Series(["1.1", "2.2", "3.3"])), "float")

        # 3. Boolean detection
        self.assertEqual(infer_column_datatype(pd.Series([True, False, True])), "boolean")
        self.assertEqual(infer_column_datatype(pd.Series(["True", "False", "true"])), "boolean")
        self.assertEqual(infer_column_datatype(pd.Series(["yes", "no", "yes"])), "boolean")

        # 4. Date detection
        self.assertEqual(infer_column_datatype(pd.Series(["2025-01-01", "2025-12-31"])), "date")
        self.assertEqual(infer_column_datatype(pd.Series(["01/01/2025", "12/31/2025"])), "date")

        # 5. String detection
        self.assertEqual(infer_column_datatype(pd.Series(["apple", "banana", "cherry"])), "string")

        # 6. Unknown detection
        self.assertEqual(infer_column_datatype(pd.Series([np.nan, None])), "unknown")


    def test_csv_parser(self):
        csv_data = "id,name,active,salary\n1,John,true,50000.5\n2,Jane,false,60000.0\n"
        parser = CSVParser()
        result = parser.parse(csv_data.encode('utf-8'), "test.csv")
        
        self.assertEqual(result["filename"], "test.csv")
        self.assertEqual(result["file_type"], "csv")
        self.assertEqual(len(result["sheets"]), 1)
        
        sheet = result["sheets"][0]
        self.assertEqual(sheet["sheet_name"], "test")
        self.assertFalse(sheet["is_empty"])
        self.assertEqual(len(sheet["columns"]), 4)

        # Validate column 0 (id)
        col_id = sheet["columns"][0]
        self.assertEqual(col_id["name"], "id")
        self.assertEqual(col_id["datatype"], "integer")
        self.assertEqual(col_id["order"], 0)
        self.assertEqual(col_id["sample_values"], [1, 2])

        # Validate column 2 (active)
        col_active = sheet["columns"][2]
        self.assertEqual(col_active["name"], "active")
        self.assertEqual(col_active["datatype"], "boolean")

        # Validate column 3 (salary)
        col_salary = sheet["columns"][3]
        self.assertEqual(col_salary["name"], "salary")
        self.assertEqual(col_salary["datatype"], "float")


    def test_json_parser_list_records(self):
        json_data = [
            {"id": 1, "name": "John", "hired": "2025-01-01"},
            {"id": 2, "name": "Jane", "hired": "2025-02-01"}
        ]
        parser = JSONParser()
        result = parser.parse(json.dumps(json_data).encode('utf-8'), "test.json")

        self.assertEqual(result["file_type"], "json")
        sheet = result["sheets"][0]
        self.assertEqual(len(sheet["columns"]), 3)
        self.assertEqual(sheet["columns"][0]["name"], "id")
        self.assertEqual(sheet["columns"][1]["name"], "name")
        self.assertEqual(sheet["columns"][2]["datatype"], "date")


    def test_json_parser_sheets(self):
        json_data = {
            "department": [
                {"dep_id": 1, "dep_name": "Sales"},
                {"dep_id": 2, "dep_name": "HR"}
            ],
            "employee": [
                {"emp_id": 101, "dep_id": 1, "emp_name": "Alice"}
            ]
        }
        parser = JSONParser()
        result = parser.parse(json.dumps(json_data).encode('utf-8'), "multi.json")

        self.assertEqual(len(result["sheets"]), 2)
        sheets = {s["sheet_name"]: s for s in result["sheets"]}
        self.assertIn("department", sheets)
        self.assertIn("employee", sheets)
        
        self.assertEqual(len(sheets["department"]["columns"]), 2)
        self.assertEqual(sheets["employee"]["columns"][2]["name"], "emp_name")


    def test_excel_parser_multiple_sheets(self):
        # Create a temp Excel file
        temp_dir = tempfile.mkdtemp()
        excel_path = os.path.join(temp_dir, "test.xlsx")
        
        df_patients = pd.DataFrame({"patient_id": [1, 2], "age": [30, 45]})
        df_visits = pd.DataFrame({"visit_id": [101, 102], "patient_id": [1, 2]})
        
        with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
            df_patients.to_excel(writer, sheet_name="Patients", index=False)
            df_visits.to_excel(writer, sheet_name="Visits", index=False)
            
        with open(excel_path, "rb") as f:
            content = f.read()
            
        shutil.rmtree(temp_dir)
        
        parser = ExcelParser()
        result = parser.parse(content, "test.xlsx")
        
        self.assertEqual(result["file_type"], "excel")
        self.assertEqual(len(result["sheets"]), 2)
        
        sheets = {s["sheet_name"]: s for s in result["sheets"]}
        self.assertIn("Patients", sheets)
        self.assertIn("Visits", sheets)
        
        self.assertEqual(sheets["Patients"]["columns"][0]["name"], "patient_id")
        self.assertEqual(sheets["Patients"]["columns"][1]["name"], "age")


    def test_pdf_table_heuristic(self):
        pdf_text = (
            "Header Page\n"
            "This is some narrative text that should not form a table.\n\n"
            "Emp_ID    Emp_Name      Salary      Status\n"
            "1001      Bob Smith     55000.00    Active\n"
            "1002      Alice Doe     65000.00    Inactive\n"
            "1003      Charlie       42000.00    Active\n"
        )
        
        tables = extract_tables_from_pdf_text(pdf_text)
        self.assertEqual(len(tables), 1)
        
        df = tables[0]
        self.assertEqual(len(df), 3)
        self.assertEqual(list(df.columns), ["Emp_ID", "Emp_Name", "Salary", "Status"])
        self.assertEqual(df.iloc[0]["Emp_ID"], "1001")


    def test_schema_manager_lifecycle(self):
        temp_dir = tempfile.mkdtemp()
        manager = SchemaManager(storage_dir=temp_dir)
        
        test_schema = {
            "filename": "test.csv",
            "file_type": "csv",
            "sheets": [
                {
                    "sheet_name": "test",
                    "is_empty": False,
                    "columns": [
                        {"name": "id", "datatype": "integer", "order": 0, "constraints": {}}
                    ]
                }
            ]
        }
        
        # Save
        schema_id = manager.save_schema(test_schema)
        self.assertIsNotNone(schema_id)
        
        # Retrieve
        retrieved = manager.get_schema(schema_id)
        self.assertEqual(retrieved["filename"], "test.csv")
        self.assertEqual(retrieved["schema_id"], schema_id)
        
        # List
        schemas_list = manager.list_schemas()
        self.assertEqual(len(schemas_list), 1)
        self.assertEqual(schemas_list[0]["schema_id"], schema_id)
        self.assertEqual(schemas_list[0]["sheet_count"], 1)

        # Delete
        success = manager.delete_schema(schema_id)
        self.assertTrue(success)
        self.assertIsNone(manager.get_schema(schema_id))
        
        shutil.rmtree(temp_dir)


    def test_parser_factory(self):
        self.assertIsInstance(ParserFactory.get_parser("file.xlsx"), ExcelParser)
        self.assertIsInstance(ParserFactory.get_parser("file.xls"), ExcelParser)
        self.assertIsInstance(ParserFactory.get_parser("data.csv"), CSVParser)
        self.assertIsInstance(ParserFactory.get_parser("config.json"), JSONParser)
        self.assertIsInstance(ParserFactory.get_parser("report.pdf"), PDFParser)
        
        with self.assertRaises(UnsupportedFormatError):
            ParserFactory.get_parser("photo.png")


if __name__ == "__main__":
    unittest.main()
