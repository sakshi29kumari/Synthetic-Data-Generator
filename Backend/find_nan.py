import sys
import io
import math
import pandas as pd

backend_path = r"c:\Users\SakshiKumari\OneDrive - Humigent\Desktop\Synthetic_Pharma_Data_Generator\Backend"
sys.path.insert(0, backend_path)

from dynamic.schema_reader import ExcelParser

def find_nans(val, path=""):
    if isinstance(val, dict):
        for k, v in val.items():
            find_nans(v, f"{path}.{k}" if path else str(k))
    elif isinstance(val, list):
        for idx, item in enumerate(val):
            find_nans(item, f"{path}[{idx}]")
    elif isinstance(val, float) and math.isnan(val):
        print(f"Float NaN found at path: {path}")
    elif val is pd.NA:
        print(f"pd.NA found at path: {path}")

try:
    with open(r"C:\Users\SakshiKumari\Downloads\Finthrive DD.xlsx", "rb") as f:
        content = f.read()
    
    parser = ExcelParser()
    res = parser.parse(content, "Finthrive DD.xlsx")
    find_nans(res)
except Exception as e:
    import traceback
    traceback.print_exc()
