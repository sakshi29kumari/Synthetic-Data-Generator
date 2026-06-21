import re
from difflib import SequenceMatcher

class SemanticResolutionEngine:
    def __init__(self):
        # Universal fallback categorization keywords (No industry hardcoding)
        self.code_keywords = ['code', 'id', 'key', 'num', 'npi', 'stat']
        self.text_keywords = ['desc', 'name', 'text', 'comment', 'note', 'source']
        self.date_keywords = ['date', 'dt', 'time', 'year', 'day']

    def normalize_name(self, name: str) -> str:
        if not name: return ""
        return re.sub(r'[^a-zA-Z0-9]', '', name).lower()

    def resolve_column(self, col_meta: dict) -> dict:
        name = col_meta.get("name", "")
        datatype = str(col_meta.get("datatype", "")).lower()
        description = str(col_meta.get("description", "")).lower()
        sample_values = col_meta.get("sample_values", [])
        
        normalized = self.normalize_name(name)
        
        # Base dictionary/pattern checking (Jo aapne lagaya hai)
        # ... (Aapka existing dictionary lookup code) ...

        # ----- 🌟 NEW DYNAMIC LAYERS TO FIX FAKE WORDS 🌟 -----
        
        constraints = {}
        
        # Layer 1: Description se dynamically Enums/Choices nikalna (e.g., M=Male, F=Female)
        if description and description != "none":
            enum_matches = re.findall(r'([A-Za-z0-9_-]+)\s*=\s*[A-Za-z0-9_\s-]+', description)
            if enum_matches:
                constraints['choices'] = [m.strip().upper() for m in enum_matches]

        # Layer 2: Rule-Based Semantic Redirection instead of pure 'GENERIC'
        semantic_type = "GENERIC_TEXT"
        generator_hint = "text_generator"
        
        # Check if it's a Code/ID/Identifier
        if any(kw in normalized for kw in self.code_keywords) or 'int' in datatype:
            if 'int' in datatype:
                semantic_type = "GENERIC_INT_CODE"
                generator_hint = "numeric_code_generator"
            else:
                semantic_type = "GENERIC_ALPHA_CODE"
                generator_hint = "alphanumeric_code_generator"
                
        # Check if it's explicitly Text/Description
        elif any(kw in normalized for kw in self.text_keywords):
            semantic_type = "GENERIC_TEXT"
            generator_hint = "text_generator"
            
        # Check for Date fields
        elif any(kw in normalized for kw in self.date_keywords) or 'date' in datatype:
            semantic_type = "DATE"
            generator_hint = "date_generator"

        # Layer 3: Agar choices mili hain toh rule overwrite karo
        if 'choices' in constraints and constraints['choices']:
            semantic_type = "ENUM_CHOICE"
            generator_hint = "enum_generator"

        return {
            "name": name,
            "semantic_type": semantic_type,
            "generator_hint": generator_hint,
            "constraints": constraints,
            "datatype": datatype
        }