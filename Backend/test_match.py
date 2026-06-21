cols_lower = ['file', 'category', 'primarykey', 'relationship', 'description']

has_table_col = any(any(t in c for t in ["table", "file", "entity", "sheet"]) for c in cols_lower)
has_column_col = any(any(col in c for col in ["column", "field"]) for c in cols_lower)
has_meta_col = any(any(m in c for m in ["desc", "comment", "category", "rows", "count", "primary", "pk", "relation"]) for c in cols_lower)

print("has_table_col:", has_table_col)
print("has_column_col:", has_column_col)
print("has_meta_col:", has_meta_col)
print("Match?", has_table_col and not has_column_col and has_meta_col)
