import re
import pandas as pd
import random
import calendar
from datetime import datetime, timedelta
from typing import List, Dict, Any, Tuple
from simpleeval import SimpleEval

def parse_date(date_str: str, default: datetime) -> datetime:
    if not date_str:
        return default
    date_str = str(date_str).strip()
    if date_str.lower() in ("yyyy-mm-dd", "yyyy-mm-dd", "null", "none", ""):
        return default
    # Try common formats
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y", "%Y/%m/%d", "%b-%y", "%B-%Y"):
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    return default

def add_days(date_str: str, days) -> str:
    try:
        days_val = int(float(days))
    except (ValueError, TypeError):
        days_val = 0
    dt = parse_date(date_str, datetime.now())
    new_dt = dt + timedelta(days=days_val)
    return new_dt.strftime("%Y-%m-%d")

def add_months(date_str: str, months) -> str:
    try:
        months_val = int(float(months))
    except (ValueError, TypeError):
        months_val = 0
    dt = parse_date(date_str, datetime.now())
    month = dt.month - 1 + months_val
    year = dt.year + month // 12
    month = month % 12 + 1
    # Handle end of month day clipping (e.g. Jan 31 + 1 month -> Feb 28/29)
    day = min(dt.day, calendar.monthrange(year, month)[1])
    new_dt = datetime(year, month, day)
    return new_dt.strftime("%Y-%m-%d")

def sanitize_name(name: str) -> str:
    """
    Sanitizes column names to be valid python variable names.
    e.g., 'Attainment %' -> 'Attainment_pct'
          'IC Payout $' -> 'IC_Payout_usd'
          'Region ID' -> 'Region_ID'
    """
    # Replace specific characters
    cleaned = name.replace("%", "pct").replace("$", "usd").replace(" ", "_").replace("-", "_")
    # Keep only alphanumeric and underscores
    cleaned = "".join(c for c in cleaned if c.isalnum() or c == "_")
    # If starts with a digit, prepend underscore
    if cleaned and cleaned[0].isdigit():
        cleaned = "_" + cleaned
    return cleaned

def extract_variables(formula: str, sanitized_fields: Dict[str, str]) -> List[str]:
    """
    Finds which sanitized field names are present in the formula.
    """
    # Find all words/identifiers in formula
    words = re.findall(r'\b[a-zA-Z_][a-zA-Z0-9_]*\b', formula)
    dependencies = []
    
    # Check if word matches any of the sanitized field names
    for word in words:
        for orig_name, sanitized_name in sanitized_fields.items():
            if word == sanitized_name and orig_name not in dependencies:
                dependencies.append(orig_name)
    return dependencies

def topological_sort(dependencies: Dict[str, List[str]]) -> List[str]:
    """
    Sorts calculated fields based on their dependencies.
    """
    visited = {}
    order = []
    
    def visit(node):
        if visited.get(node) == 1:
            return
        if visited.get(node) == -1:
            raise ValueError(f"Circular dependency detected involving '{node}'")
        
        visited[node] = -1  # Temporary mark
        for dep in dependencies.get(node, []):
            if dep in dependencies:  # Only visit nodes that are part of the calculated set
                visit(dep)
        visited[node] = 1  # Permanent mark
        order.append(node)
        
    for node in dependencies:
        visit(node)
    return order

def evaluate_formulas(df: pd.DataFrame, fields_config: List[Dict[str, Any]]) -> pd.DataFrame:
    """
    Evaluates calculated fields in topological order using simpleeval.
    """
    # Map original names to sanitized names
    all_col_names = list(df.columns)
    calculated_fields = [f for f in fields_config if f.get("type") == "calculated"]
    
    if not calculated_fields:
        return df

    # Prepare sanitation mapping
    sanitized_fields = {col: sanitize_name(col) for col in all_col_names}
    for f in calculated_fields:
        sanitized_fields[f["name"]] = sanitize_name(f["name"])

    # Build dependency graph
    dependencies = {}
    formulas = {}
    for f in calculated_fields:
        name = f["name"]
        formula = f["formula"]
        dependencies[name] = extract_variables(formula, sanitized_fields)
        formulas[name] = formula

    # Sort nodes in evaluation order
    try:
        eval_order = topological_sort(dependencies)
    except ValueError as e:
        raise ValueError(f"Formula Error: {str(e)}")

    # Add calculated columns to DataFrame if not present
    for name in eval_order:
        if name not in df.columns:
            df[name] = None

    # Evaluate row-by-row
    for idx, row in df.iterrows():
        # Build local environment variables for simpleeval
        env = {}
        for col in df.columns:
            val = row[col]
            sanitized_key = sanitized_fields.get(col, sanitize_name(col))
            env[sanitized_key] = val

        evaluator = SimpleEval(names=env)
        
        # Add some helper functions to evaluator
        evaluator.functions = {
            "min": min,
            "max": max,
            "abs": abs,
            "round": round,
            "int": int,
            "float": float,
            "add_days": lambda d, dy: add_days(d, dy),
            "add_months": lambda d, m: add_months(d, m),
            "random_int": lambda mn, mx: random.randint(int(mn), int(mx)),
            "random_float": lambda mn, mx, dec=2: round(random.uniform(float(mn), float(mx)), int(dec)),
            "if_else": lambda cond, t, f: t if cond else f
        }

        # Evaluate each formula in correct order
        for name in eval_order:
            formula = formulas[name]
            
            # Map sanitized variables in formula
            sanitized_formula = formula
            sorted_orig_names = sorted(sanitized_fields.keys(), key=len, reverse=True)
            for orig in sorted_orig_names:
                sanitized_formula = re.sub(
                    r'\b' + re.escape(orig) + r'\b',
                    sanitized_fields[orig],
                    sanitized_formula
                )

            try:
                result = evaluator.eval(sanitized_formula)
                df.at[idx, name] = result
                # Update environment for downstream calculations in the same row
                evaluator.names[sanitized_fields[name]] = result
            except Exception as e:
                df.at[idx, name] = None  # fallback value

    return df
