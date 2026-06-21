from dynamic.registry import generator_registry
from dynamic.unique_manager import is_unique, reset
from dynamic.formula_engine import apply_custom_formulas

def generate_dataset(schema):

    reset()

    data = []

    for i in range(schema["num_records"]):

        row = {}

        for field in schema["fields"]:

            generator = generator_registry[field["type"]]

            while True:

                try:

                    value=generator(field,row)

                except TypeError:

                     value=generator(field)

                if not field.get("unique", False):
                    break

                if is_unique(field["name"], value):
                    break

            row[field["name"]] = value

        custom_formulas = schema.get("custom_formulas")
        if custom_formulas:
            row = apply_custom_formulas(row, custom_formulas)

        data.append(row)

    return data


import pandas as pd
from typing import Dict, Any
from dynamic.column_intelligence import UniversalSchemaIntelligence, FastUniversalIntelligence
from dynamic.synthetic_data_generator import DynamicReflectiveFactory

def execute_zero_hardcode_pipeline(normalized_tables: Dict[str, pd.DataFrame], num_rows: int = 20) -> Dict[str, pd.DataFrame]:
    analyzer = FastUniversalIntelligence()
    factory = DynamicReflectiveFactory()
    
    blueprint = {}
    output_dataframes = {}

    # Phase A: Batch Processing (One LLM request per table sheet instead of per row!)
    for table_name, df in normalized_tables.items():
        clean_table = str(table_name).lower().strip()
        df.columns = [str(c).strip() for c in df.columns]
        
        # Gather all column structural definitions for this sheet
        schema_rows_payload = []
        for _, row in df.iterrows():
            col_name = str(row.get('Column Name', row.get('column_name', ''))).strip()
            dt = str(row.get('Data Type', row.get('data_type', ''))).strip()
            desc = str(row.get('Description', row.get('description', ''))).strip()
            
            if not col_name or col_name.lower() == 'nan':
                continue
                
            schema_rows_payload.append({
                "column_name": col_name,
                "data_type": dt,
                "description": desc
            })
            
        # Invoke the Batch LLM Profiler
        blueprint[clean_table] = analyzer.analyze_table_schema_batch(clean_table, schema_rows_payload)

    # Phase B: Dynamic Generation
    for table_name, columns_meta in blueprint.items():
        table_rows = []
        for i in range(num_rows):
            row_data = {}
            for col_name, rules in columns_meta.items():
                # Generate values with zero hardcoded constraints
                row_data[col_name] = factory.generate_value(col_name, rules, row_idx=i)
            table_rows.append(row_data)
            
        output_dataframes[table_name] = pd.DataFrame(table_rows)

    return output_dataframes