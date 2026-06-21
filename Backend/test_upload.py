import requests
import traceback
import sys
import os

if len(sys.argv) < 2:
    print("Usage: python test_upload.py <path_to_excel_file>")
    sys.exit(1)

file_path = sys.argv[1]

if not os.path.exists(file_path):
    print(f"Error: File not found: {file_path}")
    sys.exit(1)

file_name = os.path.basename(file_path)

try:
    url = "http://127.0.0.1:8000/schema/extract"
    with open(file_path, "rb") as f:
        files = {"file": (file_name, f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        r = requests.post(url, files=files)
    print("Status Code:", r.status_code)
    print("Response text:", r.text)
except Exception as e:
    traceback.print_exc()
