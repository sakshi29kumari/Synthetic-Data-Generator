import sys
import io
import pandas as pd

backend_path = r"c:\Users\SakshiKumari\OneDrive - Humigent\Desktop\Synthetic_Pharma_Data_Generator\Backend"
sys.path.insert(0, backend_path)

with open(r"C:\Users\SakshiKumari\Downloads\Finthrive DD.xlsx", "rb") as f:
    content = f.read()

excel_file = pd.ExcelFile(io.BytesIO(content))
valid_sheets = []
for name in excel_file.sheet_names:
    try:
        df = excel_file.parse(name)
        if not df.empty and len(df.columns) > 0 and not df.dropna(how='all').empty:
            valid_sheets.append((name, df))
    except Exception:
        continue

for name, df in valid_sheets:
    cols_lower = [str(c).lower().strip() for c in df.columns]
    
    has_table_col = any(any(t in c for t in ["table", "file", "entity", "sheet"]) for c in cols_lower)
    has_column_col = any(any(col in c for col in ["column", "field"]) for c in cols_lower)
    has_meta_col = any(any(m in c for m in ["desc", "comment", "category", "rows", "count", "primary", "pk", "relation"]) for c in cols_lower)
    
    if name == "Table-Relationship":
        print(f"Sheet: {name}")
        print(f"  cols_lower: {cols_lower}")
        print(f"  has_table_col: {has_table_col}, has_column_col: {has_column_col}, has_meta_col: {has_meta_col}")
        print(f"  Is DataModel? {has_table_col and not has_column_col and has_meta_col}")
