import sys
import os
import traceback

class MockFile:
    def __init__(self, content):
        self.content = content
    def read(self):
        return self.content

class MockUploadFile:
    def __init__(self, filename, content):
        self.filename = filename
        self.file = MockFile(content)

try:
    with open(r"C:\Users\SakshiKumari\Downloads\Finthrive DD.xlsx", "rb") as f:
        content = f.read()
    
    mock_file = MockUploadFile("Finthrive DD.xlsx", content)
    
    from main import extract_schema_endpoint
    res = extract_schema_endpoint(mock_file)
    print("Endpoint succeeded!")
    print("Keys:", res.keys())
except Exception as e:
    print("Exception in endpoint call:")
    traceback.print_exc()
