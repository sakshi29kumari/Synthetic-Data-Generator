from copy import deepcopy


class UISBuilder:

    def __init__(self):
        pass

    def build(self, parsed_schema):

        uis = {
            "metadata": {
                "filename": parsed_schema.get("filename"),
                "file_type": parsed_schema.get("file_type"),
                "sheet_count": len(parsed_schema.get("sheets", []))
            },

            "entities": [],

            "relationships": [],

            "constraints": [],

            "semantic_candidates": []
        }

        for sheet in parsed_schema.get("sheets", []):

            entity = self._build_entity(sheet)

            uis["entities"].append(entity)

        return uis

    def _build_entity(self, sheet):

        entity = {

            "name": sheet.get("sheet_name"),

            "row_count": sheet.get("row_count"),

            "is_empty": sheet.get("is_empty", False),

            "columns": []
        }

        for col in sheet.get("columns", []):

            entity["columns"].append(

                self._build_column(col)

            )

        return entity

    def _build_column(self, col):

        return {

            "name": col.get("name"),

            "datatype": col.get("datatype"),

            "order": col.get("order"),

            "nullable": col.get("nullable", True),

            "unique": col.get("unique", False),

            "description": col.get("description"),

            "sample_values": deepcopy(
                col.get("sample_values", [])
            ),

            "constraints": deepcopy(
                col.get("constraints", {})
            ),

            "semantic": None,

            "generator": None,

            "confidence": 0.0
        }