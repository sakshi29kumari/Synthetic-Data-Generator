import unittest
import io
import os
import shutil
import tempfile
import pandas as pd
from dynamic.schema_reader import (
    parse_description_metadata,
    ExcelParser,
    InvalidFileError
)

class TestDataDictionaryParser(unittest.TestCase):

    def test_parse_description_metadata(self):
        # 1. Categories / Enumerations detection
        desc1 = "The user status. Allowed values: Active, Inactive, Pending."
        meta1 = parse_description_metadata(desc1)
        self.assertIn("categories", meta1)
        self.assertEqual(meta1["categories"], ["Active", "Inactive", "Pending"])

        desc1b = "Enum: Retail; Wholesale; Corporate"
        meta1b = parse_description_metadata(desc1b)
        self.assertIn("categories", meta1b)
        self.assertEqual(meta1b["categories"], ["Retail", "Wholesale", "Corporate"])

        # 2. Date formats detection
        desc2 = "Transaction timestamp. Date format: YYYY-MM-DD"
        meta2 = parse_description_metadata(desc2)
        self.assertEqual(meta2.get("date_format"), "YYYY-MM-DD")

        desc2b = "Format: DD/MM/YYYY"
        meta2b = parse_description_metadata(desc2b)
        self.assertEqual(meta2b.get("date_format"), "DD/MM/YYYY")

        # 3. Master table joins / Relationships detection
        desc3 = "Foreign key reference. FK to patients.patient_id"
        meta3 = parse_description_metadata(desc3)
        self.assertEqual(meta3.get("parent_table"), "patients")
        self.assertEqual(meta3.get("parent_field"), "patient_id")

        desc3b = "Joins to employees on emp_id"
        meta3b = parse_description_metadata(desc3b)
        self.assertEqual(meta3b.get("parent_table"), "employees")
        self.assertEqual(meta3b.get("parent_field"), "emp_id")

        desc3c = "References departments(dept_id)"
        meta3c = parse_description_metadata(desc3c)
        self.assertEqual(meta3c.get("parent_table"), "departments")
        self.assertEqual(meta3c.get("parent_field"), "dept_id")

        # 4. Pattern fields detection
        desc4 = "The internal patient reference. Pattern: PAT-######"
        meta4 = parse_description_metadata(desc4)
        self.assertEqual(meta4.get("pattern_value"), "PAT-######")

        # 5. Key-value categories and Master joins
        desc5 = "Gender of patient. M=Male, F=Female, U=Unknown"
        meta5 = parse_description_metadata(desc5)
        self.assertEqual(meta5.get("categories"), ["M", "F", "U"])
        self.assertEqual(meta5.get("category_mapping"), {"M": "Male", "F": "Female", "U": "Unknown"})

        desc6 = "Join to Marital Status Master"
        meta6 = parse_description_metadata(desc6)
        self.assertEqual(meta6.get("parent_table"), "Marital Status Master")

    def test_excel_multi_sheet_data_dictionary(self):
        # Create a temp Excel file representing a multi-sheet dictionary
        temp_dir = tempfile.mkdtemp()
        excel_path = os.path.join(temp_dir, "data_dictionary.xlsx")
        
        # 1. DataModel sheet
        df_model = pd.DataFrame({
            "Table Name": ["Patients", "Visits"],
            "Description": ["Main patient entity table", "Visit encounters table"],
            "Expected Rows": [200, 1000]
        })
        
        # 2. Relationships sheet
        df_rels = pd.DataFrame({
            "Parent Table": ["Patients"],
            "Parent Column": ["patient_id"],
            "Child Table": ["Visits"],
            "Child Column": ["patient_id"]
        })
        
        # 3. Individual table sheet: Patients
        df_patients = pd.DataFrame({
            "Field No": [1, 2, 3],
            "Column Name": ["patient_id", "first_name", "status"],
            "DataType": ["string", "string", "string"],
            "Length": [50, 100, 20],
            "Key": ["PK", "", ""],
            "Description": [
                "Unique Patient Identifier. Pattern: PAT-#####",
                "Patient first name.",
                "Status of the patient. Allowed values: Active, Inactive"
            ]
        })
        
        # 4. Individual table sheet: Visits
        df_visits = pd.DataFrame({
            "Field No": [1, 2, 3],
            "Column Name": ["visit_id", "patient_id", "visit_date"],
            "DataType": ["integer", "string", "date"],
            "Length": [10, 50, 10],
            "Key": ["PK", "FK", ""],
            "Description": [
                "Unique Visit ID.",
                "FK to Patients table.",
                "Date of the visit. Date format: YYYY-MM-DD"
            ]
        })

        with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
            df_model.to_excel(writer, sheet_name="DataModel", index=False)
            df_rels.to_excel(writer, sheet_name="Relationships", index=False)
            df_patients.to_excel(writer, sheet_name="Patients", index=False)
            df_visits.to_excel(writer, sheet_name="Visits", index=False)

        with open(excel_path, "rb") as f:
            content = f.read()
            
        shutil.rmtree(temp_dir)
        
        parser = ExcelParser()
        result = parser.parse(content, "data_dictionary.xlsx")
        
        self.assertEqual(result["file_type"], "excel_specification")
        self.assertEqual(len(result["sheets"]), 2)
        
        sheets = {s["sheet_name"]: s for s in result["sheets"]}
        self.assertIn("Patients", sheets)
        self.assertIn("Visits", sheets)
        
        # Verify row counts
        self.assertEqual(sheets["Patients"]["row_count"], 200)
        self.assertEqual(sheets["Visits"]["row_count"], 1000)
        
        # Verify columns in Patients
        pat_cols = {c["name"]: c for c in sheets["Patients"]["columns"]}
        self.assertIn("patient_id", pat_cols)
        self.assertIn("first_name", pat_cols)
        self.assertIn("status", pat_cols)
        
        self.assertEqual(pat_cols["patient_id"]["constraints"]["pattern_value"], "PAT-#####")
        self.assertEqual(pat_cols["status"]["datatype"], "category")
        self.assertEqual(pat_cols["status"]["constraints"]["categories"], ["Active", "Inactive"])
        
        # Verify relationships parsed
        visit_cols = {c["name"]: c for c in sheets["Visits"]["columns"]}
        self.assertEqual(visit_cols["patient_id"]["constraints"]["parent_table"], "Patients")
        self.assertEqual(visit_cols["patient_id"]["constraints"]["parent_field"], "patient_id")
        self.assertEqual(visit_cols["visit_date"]["constraints"]["date_format"], "YYYY-MM-DD")

if __name__ == "__main__":
    unittest.main()
