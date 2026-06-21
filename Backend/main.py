from fastapi import FastAPI, HTTPException, UploadFile, File
import io
import json 
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, List, Dict, Any

from models.dynamic_schema import DynamicRequest
from dynamic.schema_parser import parse_schema
from dynamic.orchestrator import generate_dataset

from graph.builder import app as graph_app
from export.csv_export import create_csv, create_combined_export, create_custom_export
from database.curd import (
    get_hcp_preview, 
    get_rx_preview, 
    get_rep_preview, 
    get_custom_preview,
    get_dataset_history
)

app = FastAPI(title="Synthetic Pharma Data Generator")

from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
@app.get("/")
def home():
    return {
        "message": "Synthetic Pharma Data Generator"
    }

@app.post("/generate")
def generate_endpoint(request: Dict[str, Any]):
    try:
        inputs = {"request": request}
        result = graph_app.invoke(inputs)
        return result
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")
@app.get("/preview/{batch_id}")
def preview(batch_id: str):
    custom_preview = get_custom_preview(batch_id, limit=10)
    if custom_preview:
        return {
            "batch_id": batch_id,
            "custom": custom_preview,
            "dataset_name": "custom_dataset",
            "source": "database"
        }

    hcp_preview = get_hcp_preview(batch_id=batch_id, limit=10)
    rx_preview = get_rx_preview(batch_id=batch_id, limit=10)
    rep_preview = get_rep_preview(batch_id=batch_id, limit=10)

    if not hcp_preview and not rx_preview and not rep_preview:
        raise HTTPException(
            status_code=404,
            detail="Batch ID not found"
        )

    return {
        "batch_id": batch_id,
        "hcp": hcp_preview,
        "rx": rx_preview,
        "rep_activity": rep_preview,
        "source": "database"
    }

@app.get("/download/{batch_id}")
def download(batch_id: str):
    custom_data = get_custom_preview(batch_id, limit=10000)
    if custom_data:
        filename = create_custom_export(custom_data, batch_id, "custom_dataset")
        media = "application/zip" if filename.endswith(".zip") else "text/csv"
        return FileResponse(
            filename,
            media_type=media,
            filename=filename
        )

    data = {
        "hcp": get_hcp_preview(batch_id=batch_id, limit=10000),
        "rx": get_rx_preview(batch_id=batch_id, limit=10000),
        "rep_activity": get_rep_preview(batch_id=batch_id, limit=10000)
    }
    if not data["hcp"] and not data["rx"] and not data["rep_activity"]:
        raise HTTPException(
            status_code=404,
            detail="Batch not found"
        )

    filename = create_combined_export(data, batch_id)
    return FileResponse(
        filename,
        media_type="application/zip",
        filename=filename
    )

@app.get("/preview-db")
def preview_db():
    return get_hcp_preview()

@app.get("/datasets")
def get_datasets():
    try:
        return get_dataset_history()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch dataset history: {str(e)}")


from dynamic.schema_parser import ParserFactory, SchemaManager, SchemaParserError
from dynamic.column_intelligence import enrich_schema

schema_manager = SchemaManager()

@app.post("/schema/extract")
def extract_schema_endpoint(file: UploadFile = File(...)):
    filename = file.filename
    try:
        content = file.file.read()
        parser = ParserFactory.get_parser(filename)
        extracted = parser.parse(content, filename)
        extracted = enrich_schema(extracted)
        schema_id = schema_manager.save_schema(extracted)
        return {
            "status": "success",
            "schema_id": schema_id,
            "schema": extracted
        }
    except SchemaParserError as spe:
        raise HTTPException(status_code=400, detail=str(spe))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Schema extraction failed: {str(e)}")

@app.get("/schema/list")
def list_schemas_endpoint():
    try:
        return schema_manager.list_schemas()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list schemas: {str(e)}")

@app.get("/schema/{schema_id}")
def get_schema_endpoint(schema_id: str):
    schema = schema_manager.get_schema(schema_id)
    if not schema:
        raise HTTPException(status_code=404, detail=f"Schema with ID {schema_id} not found.")
    return schema

@app.delete("/schema/{schema_id}")
def delete_schema_endpoint(schema_id: str):
    success = schema_manager.delete_schema(schema_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Schema with ID {schema_id} not found.")
    return {"status": "success", "message": f"Deleted schema {schema_id}"}


@app.post("/generate/dynamic")
def generate_dynamic(data: DynamicRequest):

    parsed=parse_schema(data)

    dataset=generate_dataset(parsed)

    return {

        "status":"success",

        "data":dataset

    }


class ValidateFormulaRequest(BaseModel):
    expression: str
    sample_row: Dict[str, Any]


@app.post("/validate-formula")
def validate_formula_endpoint(request: ValidateFormulaRequest):
    try:
        from simpleeval import simple_eval
        res = simple_eval(request.expression, names=request.sample_row)
        return {
            "valid": True,
            "result": res,
            "error": None
        }
    except Exception as e:
        return {
            "valid": False,
            "result": None,
            "error": str(e)
        }


# --- Blueprint Generator Endpoints ---

from dynamic.blueprint_generator import generate_blueprint, BlueprintManager

blueprint_manager = BlueprintManager()

@app.post("/blueprint/generate/{schema_id}")
def generate_blueprint_endpoint(schema_id: str):
    """Generate a blueprint from an existing enriched schema."""
    schema = schema_manager.get_schema(schema_id)
    if not schema:
        raise HTTPException(status_code=404, detail=f"Schema with ID {schema_id} not found.")
    try:
        blueprint = generate_blueprint(schema)
        blueprint_id = blueprint_manager.save_blueprint(blueprint)
        return {
            "status": "success",
            "blueprint_id": blueprint_id,
            "blueprint": blueprint
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Blueprint generation failed: {str(e)}")

@app.get("/blueprint/list")
def list_blueprints_endpoint():
    """List all stored blueprints metadata."""
    try:
        return blueprint_manager.list_blueprints()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list blueprints: {str(e)}")

@app.get("/blueprint/{blueprint_id}")
def get_blueprint_endpoint(blueprint_id: str):
    """Get a specific blueprint by ID."""
    blueprint = blueprint_manager.get_blueprint(blueprint_id)
    if not blueprint:
        raise HTTPException(status_code=404, detail=f"Blueprint with ID {blueprint_id} not found.")
    return blueprint

@app.delete("/blueprint/{blueprint_id}")
def delete_blueprint_endpoint(blueprint_id: str):
    """Delete a specific blueprint by ID."""
    success = blueprint_manager.delete_blueprint(blueprint_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Blueprint with ID {blueprint_id} not found.")
    return {"status": "success", "message": f"Deleted blueprint {blueprint_id}"}


# --- Generation Planning Endpoints ---

from dynamic.generation_planner import generate_plan, PlanningManager

planning_manager = PlanningManager()

@app.post("/planning/generate/{blueprint_id}")
def generate_plan_endpoint(blueprint_id: str):
    """Generate an execution/generation plan from an existing blueprint."""
    blueprint = blueprint_manager.get_blueprint(blueprint_id)
    if not blueprint:
        raise HTTPException(status_code=404, detail=f"Blueprint with ID {blueprint_id} not found.")
    try:
        plan = generate_plan(blueprint)
        plan_id = planning_manager.save_plan(plan)
        return {
            "status": "success",
            "plan_id": plan_id,
            "plan": plan
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Generation plan failed: {str(e)}")

@app.get("/planning/list")
def list_plans_endpoint():
    """List all stored generation plans metadata."""
    try:
        return planning_manager.list_plans()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list plans: {str(e)}")

@app.get("/planning/{plan_id}")
def get_plan_endpoint(plan_id: str):
    """Get a specific generation plan by ID."""
    plan = planning_manager.get_plan(plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail=f"Plan with ID {plan_id} not found.")
    return plan

@app.delete("/planning/{plan_id}")
def delete_plan_endpoint(plan_id: str):
    """Delete a specific generation plan by ID."""
    success = planning_manager.delete_plan(plan_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Plan with ID {plan_id} not found.")
    return {"status": "success", "message": f"Deleted plan {plan_id}"}


# --- Relationship Discovery Endpoints ---

from dynamic.relationship_discovery import discover_relationships, RelationshipManager

relationship_manager = RelationshipManager()

@app.post("/relationships/discover/{blueprint_id}")
def discover_relationships_endpoint(blueprint_id: str):
    """Run relationship discovery on a blueprint and return/save the graph."""
    blueprint = blueprint_manager.get_blueprint(blueprint_id)
    if not blueprint:
        raise HTTPException(status_code=404, detail=f"Blueprint with ID {blueprint_id} not found.")
    try:
        graph = discover_relationships(blueprint)
        graph_id = relationship_manager.save_graph(graph)
        return {
            "status": "success",
            "graph_id": graph_id,
            "graph": graph
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Relationship discovery failed: {str(e)}")

@app.get("/relationships/list")
def list_graphs_endpoint():
    """List all stored relationship graphs metadata."""
    try:
        return relationship_manager.list_graphs()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list relationship graphs: {str(e)}")

@app.get("/relationships/{graph_id}")
def get_graph_endpoint(graph_id: str):
    """Get a specific relationship graph by ID."""
    graph = relationship_manager.get_graph(graph_id)
    if not graph:
        raise HTTPException(status_code=404, detail=f"Relationship graph with ID {graph_id} not found.")
    return graph

@app.delete("/relationships/{graph_id}")
def delete_graph_endpoint(graph_id: str):
    """Delete a specific relationship graph by ID."""
    success = relationship_manager.delete_graph(graph_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Relationship graph with ID {graph_id} not found.")
    return {"status": "success", "message": f"Deleted relationship graph {graph_id}"}


# --- Data Modeling Endpoints ---

from dynamic.data_modeling import build_data_model, DataModelManager

data_model_manager = DataModelManager()

@app.post("/models/generate/{blueprint_id}")
def generate_data_model_endpoint(blueprint_id: str):
    """Generate a data model from an existing blueprint."""
    blueprint = blueprint_manager.get_blueprint(blueprint_id)
    if not blueprint:
        raise HTTPException(status_code=404, detail=f"Blueprint with ID {blueprint_id} not found.")
    
    # Optional load relationship graph and planning if they exist
    # Look up relationships by finding one matching this blueprint
    graph = None
    graphs = relationship_manager.list_graphs()
    matching_graphs = [g for g in graphs if g.get("source_blueprint_id") == blueprint_id]
    if matching_graphs:
        graph = relationship_manager.get_graph(matching_graphs[0]["graph_id"])

    plan = None
    plans = planning_manager.list_plans()
    matching_plans = [p for p in plans if p.get("source_blueprint_id") == blueprint_id]
    if matching_plans:
        plan = planning_manager.get_plan(matching_plans[0]["plan_id"])

    try:
        model = build_data_model(blueprint, plan, graph)
        model_id = data_model_manager.save_model(model)
        return {
            "status": "success",
            "model_id": model_id,
            "model": model
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Data modeling failed: {str(e)}")

@app.get("/models/list")
def list_models_endpoint():
    """List all stored data models metadata."""
    try:
        return data_model_manager.list_models()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list data models: {str(e)}")

@app.get("/models/{model_id}")
def get_model_endpoint(model_id: str):
    """Get a specific data model by ID."""
    model = data_model_manager.get_model(model_id)
    if not model:
        raise HTTPException(status_code=404, detail=f"Data model with ID {model_id} not found.")
    return model

@app.delete("/models/{model_id}")
def delete_model_endpoint(model_id: str):
    """Delete a specific data model by ID."""
    success = data_model_manager.delete_model(model_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Data model with ID {model_id} not found.")
    return {"status": "success", "message": f"Deleted data model {model_id}"}


# --- Instance Planning Endpoints ---

from dynamic.instance_planner import generate_instance_plan, InstancePlanningManager

instance_planning_manager = InstancePlanningManager()

@app.post("/instance-planning/generate/{blueprint_id}")
def generate_instance_plan_endpoint(blueprint_id: str, strategy: str = "Uniform"):
    """Generate an instance-level allocation plan from an existing blueprint / model."""
    # Find matching data model
    model = None
    models = data_model_manager.list_models()
    matching_models = [m for m in models if m.get("source_blueprint_id") == blueprint_id]
    if not matching_models:
        # Generate data model on the fly
        blueprint = blueprint_manager.get_blueprint(blueprint_id)
        if not blueprint:
            raise HTTPException(status_code=404, detail=f"Blueprint with ID {blueprint_id} not found.")
        # Load optional graph/plan
        graph = None
        graphs = relationship_manager.list_graphs()
        matching_graphs = [g for g in graphs if g.get("source_blueprint_id") == blueprint_id]
        if matching_graphs:
            graph = relationship_manager.get_graph(matching_graphs[0]["graph_id"])
        
        plan = None
        plans = planning_manager.list_plans()
        matching_plans = [p for p in plans if p.get("source_blueprint_id") == blueprint_id]
        if matching_plans:
            plan = planning_manager.get_plan(matching_plans[0]["plan_id"])
            
        model = build_data_model(blueprint, plan, graph)
        data_model_manager.save_model(model)
    else:
        model = data_model_manager.get_model(matching_models[0]["model_id"])

    try:
        inst_plan = generate_instance_plan(model, strategy)
        plan_id = instance_planning_manager.save_plan(inst_plan)
        return {
            "status": "success",
            "plan_id": plan_id,
            "plan": inst_plan
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Instance planning failed: {str(e)}")

@app.get("/instance-planning/list")
def list_instance_plans_endpoint():
    """List stored instance plans metadata."""
    try:
        return instance_planning_manager.list_plans()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list instance plans: {str(e)}")

@app.get("/instance-planning/{plan_id}")
def get_instance_plan_endpoint(plan_id: str):
    """Get a specific instance plan by ID."""
    plan = instance_planning_manager.get_plan(plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail=f"Instance plan with ID {plan_id} not found.")
    return plan

@app.delete("/instance-planning/{plan_id}")
def delete_instance_plan_endpoint(plan_id: str):
    """Delete a specific instance plan by ID."""
    success = instance_planning_manager.delete_plan(plan_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Instance plan with ID {plan_id} not found.")
    return {"status": "success", "message": f"Deleted instance plan {plan_id}"}


# --- Dynamic Synthetic Data Generation Endpoints ---

from dynamic.synthetic_data_generator import generate_dataset_from_blueprints, DatasetManager

dataset_manager = DatasetManager()

@app.post("/generation/generate/{blueprint_id}")
def generate_dataset_endpoint(blueprint_id: str, batch_size: Optional[int] = None):
    """Generates synthetic relational data from a blueprint, plan, and parent allocations."""
    blueprint = blueprint_manager.get_blueprint(blueprint_id)
    if not blueprint:
        raise HTTPException(status_code=404, detail=f"Blueprint with ID {blueprint_id} not found.")

    # Fetch topological step plan
    plan = None
    plans = planning_manager.list_plans()
    matching_plans = [p for p in plans if p.get("source_blueprint_id") == blueprint_id]
    if matching_plans:
        plan = planning_manager.get_plan(matching_plans[0]["plan_id"])
    else:
        from dynamic.generation_planner import generate_plan
        plan = generate_plan(blueprint)
        planning_manager.save_plan(plan)

    # Fetch parent-child instance plan allocations
    inst_plan = None
    inst_plans = instance_planning_manager.list_plans()
    matching_inst = [i for i in inst_plans if i.get("source_model_id") == blueprint_id or i.get("filename") == blueprint.get("filename")]
    if matching_inst:
        inst_plan = instance_planning_manager.get_plan(matching_inst[0]["plan_id"])
    else:
        # Generate model and instance plan on the fly
        model = None
        models = data_model_manager.list_models()
        matching_models = [m for m in models if m.get("source_blueprint_id") == blueprint_id]
        if matching_models:
            model = data_model_manager.get_model(matching_models[0]["model_id"])
        else:
            # Load optional graph
            graph = None
            graphs = relationship_manager.list_graphs()
            matching_graphs = [g for g in graphs if g.get("source_blueprint_id") == blueprint_id]
            if matching_graphs:
                graph = relationship_manager.get_graph(matching_graphs[0]["graph_id"])
            model = build_data_model(blueprint, plan, graph)
            data_model_manager.save_model(model)
        
        from dynamic.instance_planner import generate_instance_plan
        inst_plan = generate_instance_plan(model, "Uniform")
        instance_planning_manager.save_plan(inst_plan)

    try:
        result = generate_dataset_from_blueprints(blueprint, plan, inst_plan, batch_size)
        
        # Save output
        data_to_save = {
            "source_blueprint_id": blueprint_id,
            "filename": blueprint.get("filename", "unknown"),
            "dataset": result["dataset"],
            "metadata": result["metadata"]
        }
        dataset_id = dataset_manager.save_dataset(data_to_save)
        
        return {
            "status": "success",
            "dataset_id": dataset_id,
            "dataset": result["dataset"],
            "metadata": result["metadata"]
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Synthetic data generation failed: {str(e)}")

@app.get("/generation/list")
def list_datasets_endpoint():
    """List all stored synthetic datasets metadata."""
    try:
        return dataset_manager.list_datasets()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list datasets: {str(e)}")

@app.get("/generation/{dataset_id}")
def get_dataset_endpoint(dataset_id: str):
    """Get a specific generated dataset by ID."""
    dataset = dataset_manager.get_dataset(dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail=f"Dataset with ID {dataset_id} not found.")
    return dataset

@app.delete("/generation/{dataset_id}")
def delete_dataset_endpoint(dataset_id: str):
    """Delete a specific generated dataset by ID."""
    success = dataset_manager.delete_dataset(dataset_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Dataset with ID {dataset_id} not found.")
    return {"status": "success", "message": f"Deleted dataset {dataset_id}"}


# --- Universal Constraint Engine Endpoints ---

from dynamic.constraint_engine import ConstraintManager, resolve_dataset_constraints

constraint_manager = ConstraintManager()

class ApplyConstraintsRequest(BaseModel):
    blueprint_id: str
    custom_constraints: Optional[List[Dict[str, Any]]] = None

class SaveConstraintsRequest(BaseModel):
    constraints: List[Dict[str, Any]]

@app.post("/constraints/apply/{dataset_id}")
def apply_constraints_endpoint(dataset_id: str, req: ApplyConstraintsRequest):
    """Apply constraints to a generated dataset, resolve in-place, and persist changes."""
    dataset_data = dataset_manager.get_dataset(dataset_id)
    if not dataset_data:
        raise HTTPException(status_code=404, detail=f"Dataset with ID {dataset_id} not found.")

    blueprint = blueprint_manager.get_blueprint(req.blueprint_id)
    if not blueprint:
        raise HTTPException(status_code=404, detail=f"Blueprint with ID {req.blueprint_id} not found.")

    # If no custom constraints provided in request, load from manager
    custom_c = req.custom_constraints
    if custom_c is None:
        custom_c = constraint_manager.get_constraints(req.blueprint_id)

    try:
        resolved_result = resolve_dataset_constraints(dataset_data, blueprint, custom_c)
        
        # Save updated dataset back to disk
        dataset_data["dataset"] = resolved_result["dataset"]
        if "metadata" not in dataset_data:
            dataset_data["metadata"] = {}
        dataset_data["metadata"]["constraints_applied"] = True
        dataset_data["metadata"]["constraint_violations_resolved"] = len(resolved_result["logs"])
        
        dataset_manager.save_dataset(dataset_data, dataset_id)

        return {
            "status": "success",
            "dataset_id": dataset_id,
            "dataset": resolved_result["dataset"],
            "logs": resolved_result["logs"]
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to apply constraints: {str(e)}")

@app.get("/constraints/blueprints/{blueprint_id}")
def get_blueprint_constraints_endpoint(blueprint_id: str):
    """Extract default constraints from a blueprint's schema fields."""
    blueprint = blueprint_manager.get_blueprint(blueprint_id)
    if not blueprint:
        raise HTTPException(status_code=404, detail=f"Blueprint with ID {blueprint_id} not found.")

    extracted_constraints = []
    for sheet in blueprint.get("sheets", []):
        sheet_name = sheet.get("sheet_name")
        for col in sheet.get("columns", []):
            col_name = col.get("name")
            c_dict = col.get("constraints", {})
            datatype = col.get("datatype", "string")

            # Check unique
            if col.get("unique"):
                extracted_constraints.append({
                    "sheet": sheet_name,
                    "column": col_name,
                    "constraint_type": "unique",
                    "parameters": {},
                    "severity": "hard"
                })
            # Check nullable
            if "nullable" in c_dict:
                extracted_constraints.append({
                    "sheet": sheet_name,
                    "column": col_name,
                    "constraint_type": "nullable",
                    "parameters": {"nullable": c_dict["nullable"]},
                    "severity": "hard"
                })
            # Check range
            if "min" in c_dict or "max" in c_dict:
                extracted_constraints.append({
                    "sheet": sheet_name,
                    "column": col_name,
                    "constraint_type": "range",
                    "parameters": {"min": c_dict.get("min"), "max": c_dict.get("max")},
                    "severity": "hard"
                })
            # Check enum
            if "allowed_values" in c_dict and datatype != "date":
                extracted_constraints.append({
                    "sheet": sheet_name,
                    "column": col_name,
                    "constraint_type": "enum",
                    "parameters": {"allowed_values": c_dict["allowed_values"]},
                    "severity": "hard"
                })
            elif "categories" in c_dict and datatype != "date":
                extracted_constraints.append({
                    "sheet": sheet_name,
                    "column": col_name,
                    "constraint_type": "enum",
                    "parameters": {"allowed_values": c_dict["categories"]},
                    "severity": "hard"
                })
            # Check regex
            if "regex" in c_dict and c_dict["regex"]:
                extracted_constraints.append({
                    "sheet": sheet_name,
                    "column": col_name,
                    "constraint_type": "regex",
                    "parameters": {"pattern": c_dict["regex"]},
                    "severity": "hard"
                })
            # Check datatypes
            if datatype in ["integer", "float"]:
                extracted_constraints.append({
                    "sheet": sheet_name,
                    "column": col_name,
                    "constraint_type": "numeric",
                    "parameters": {"float": (datatype == "float")},
                    "severity": "hard"
                })
            elif datatype == "date":
                extracted_constraints.append({
                    "sheet": sheet_name,
                    "column": col_name,
                    "constraint_type": "date",
                    "parameters": {},
                    "severity": "hard"
                })
            elif datatype == "boolean":
                extracted_constraints.append({
                    "sheet": sheet_name,
                    "column": col_name,
                    "constraint_type": "boolean",
                    "parameters": {},
                    "severity": "hard"
                })

    return extracted_constraints

@app.post("/constraints/save/{blueprint_id}")
def save_custom_constraints_endpoint(blueprint_id: str, req: SaveConstraintsRequest):
    """Save custom override constraints for a specific blueprint."""
    try:
        constraint_manager.save_constraints(blueprint_id, req.constraints)
        return {"status": "success", "message": "Constraints saved successfully."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save constraints: {str(e)}")

@app.get("/constraints/load/{blueprint_id}")
def load_custom_constraints_endpoint(blueprint_id: str):
    """Load custom override constraints for a specific blueprint."""
    try:
        return constraint_manager.get_constraints(blueprint_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load constraints: {str(e)}")


# --- Integrated Data Quality Pipeline Endpoints ---

from dynamic.quality_pipeline import DataQualityPipeline, QualityManager

quality_pipeline = DataQualityPipeline()
quality_manager = QualityManager()

class RunQualityPipelineRequest(BaseModel):
    blueprint_id: str
    custom_rules: Optional[List[str]] = None
    custom_constraints: Optional[List[Dict[str, Any]]] = None

@app.post("/quality/run/{dataset_id}")
def run_quality_pipeline_endpoint(dataset_id: str, req: RunQualityPipelineRequest):
    """Run data quality validation & record repair over a synthetic dataset."""
    dataset_data = dataset_manager.get_dataset(dataset_id)
    if not dataset_data:
        raise HTTPException(status_code=404, detail=f"Dataset with ID {dataset_id} not found.")

    blueprint = blueprint_manager.get_blueprint(req.blueprint_id)
    if not blueprint:
        raise HTTPException(status_code=404, detail=f"Blueprint with ID {req.blueprint_id} not found.")

    # Fetch custom constraints if not provided
    custom_c = req.custom_constraints
    if custom_c is None:
        custom_c = constraint_manager.get_constraints(req.blueprint_id)

    try:
        result = quality_pipeline.run_pipeline(
            dataset_data, blueprint, custom_c, req.custom_rules
        )
        
        # Overwrite dataset with corrected repaired tables
        dataset_data["dataset"] = result["dataset"]
        if "metadata" not in dataset_data:
            dataset_data["metadata"] = {}
        dataset_data["metadata"]["quality_pipeline_run"] = True
        dataset_data["metadata"]["success_rate"] = result["metrics"]["success_rate"]
        
        # Save updated dataset
        dataset_manager.save_dataset(dataset_data, dataset_id)

        # Save quality report
        report_to_save = {
            "source_dataset_id": dataset_id,
            "source_blueprint_id": req.blueprint_id,
            "metrics": result["metrics"],
            "validation_errors": result["validation_errors"],
            "repairs": result["repairs"]
        }
        report_id = quality_manager.save_report(report_to_save)
        
        return {
            "status": "success",
            "report_id": report_id,
            "metrics": result["metrics"],
            "validation_errors": result["validation_errors"],
            "repairs": result["repairs"],
            "dataset": result["dataset"]
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to execute quality pipeline: {str(e)}")

@app.get("/quality/reports/list")
def list_quality_reports_endpoint():
    """List stored pipeline reports."""
    try:
        return quality_manager.list_reports()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list reports: {str(e)}")

@app.get("/quality/reports/{report_id}")
def get_quality_report_endpoint(report_id: str):
    """Retrieve details for a specific quality report."""
    report = quality_manager.get_report(report_id)
    if not report:
        raise HTTPException(status_code=404, detail=f"Report with ID {report_id} not found.")
    return report

import zipfile, asyncio
from fastapi.responses import StreamingResponse
import pandas as pd
from dynamic.synthetic_data_generator import DynamicReflectiveFactory

# Global variables context storage scopes
GLOBAL_BLUEPRINT = {}
DEPENDENCY_GRAPH = {}
SESSION_GENERATED_DATA = {}
RELATIONAL_POOLS = {}

from dynamic.column_intelligence import FastUniversalIntelligence

@app.post("/blueprint/generate/{schema_id}")
def generate_blueprint_endpoint(schema_id: str):
    global GLOBAL_BLUEPRINT, DEPENDENCY_GRAPH
    
    schema = schema_manager.get_schema(schema_id)
    if not schema:
        raise HTTPException(status_code=404, detail=f"Schema {schema_id} not found.")

    # Fresh sweep for new uploads
    GLOBAL_BLUEPRINT.clear()
    DEPENDENCY_GRAPH.clear()
    
    analyzer = FastUniversalIntelligence()
    
    # 1. Break the file down sheet by sheet
    for sheet in schema.get("sheets", []):
        table_name = sheet.get("sheet_name", "").lower().strip()
        if not table_name: continue
        
        schema_rows_payload = []
        for col in sheet.get("columns", []):
            col_name = str(col.get("name", "")).strip()
            if not col_name: continue
            schema_rows_payload.append({
                "column_name": col_name,
                "data_type": str(col.get("datatype", "")).strip(),
                "description": str(col.get("description", "")).strip()
            })
            
        # 2. Run LLM completely natively on this individual sheet
        blueprint_map = analyzer.analyze_table_schema_batch(table_name, schema_rows_payload)
        GLOBAL_BLUEPRINT[table_name] = blueprint_map
        
        # 3. Dynamic Foreign Key Relationship Tracking to support sequence logic
        for col_name, rules in blueprint_map.items():
            if rules.get("semantic_provider") == "foreign_key":
                parent_table = rules.get("references_table")
                if parent_table:
                    parent_clean = parent_table.lower().strip()
                    if table_name not in DEPENDENCY_GRAPH:
                        DEPENDENCY_GRAPH[table_name] = []
                    if parent_clean not in DEPENDENCY_GRAPH[table_name]:
                        DEPENDENCY_GRAPH[table_name].append(parent_clean)
                        
    return {
        "status": "success",
        "message": "Blueprint successfully generated via Zero-Hardcode AI Learner.",
        "blueprint": GLOBAL_BLUEPRINT,
        "dependency_graph": DEPENDENCY_GRAPH
    }

def get_topological_execution_order() -> list[str]:
    """
    DFS Graph Algorithm: Calculates the correct relational tree sequence
    so lookups / masters execute before transactional child elements.
    """
    visited = set()
    stack = []

    def dfs(node):
        if node in visited: return
        visited.add(node)
        for parent in DEPENDENCY_GRAPH.get(node, []):
            if parent in GLOBAL_BLUEPRINT:
                dfs(parent)
        stack.append(node)

    for table in GLOBAL_BLUEPRINT.keys():
        dfs(table)
    return stack

@app.get("/api/dynamic/generate-stream")
async def generate_stream_pipeline(row_count: int = 25):
    global RELATIONAL_POOLS, SESSION_GENERATED_DATA
    
    # Absolute separation layer to prevent cross leak traces across independent pipeline triggers
    RELATIONAL_POOLS.clear()
    SESSION_GENERATED_DATA.clear()

    if not GLOBAL_BLUEPRINT:
        raise HTTPException(status_code=400, detail="Blueprint cache is empty.")

    ordered_sequence = get_topological_execution_order() # Automatic Graph Sorter Dependency Logic
    factory = DynamicReflectiveFactory()

    async def event_streamer():
        for table_key in ordered_sequence:
            columns_meta = GLOBAL_BLUEPRINT[table_key]
            table_rows = []
            
            # Smart auto bounds control for master data parameters velocity
            current_rows = 5 if any(x in table_key for x in ['status', 'marital', 'relation', 'code', 'modifier']) else row_count
            
            # Smooth async interval streaming chunk emission visual feedback tracking
            await asyncio.sleep(0.4)

            for i in range(current_rows):
                row_data = {}
                for col_name, rules in columns_meta.items():
                    val = factory.generate_value(col_name, rules, row_idx=i, relational_pools=RELATIONAL_POOLS)
                    row_data[col_name] = val
                    
                    # Accumulate keys tokens dynamically to mesh foreign keys mapping matrices
                    col_norm = col_name.lower().strip()
                    if "id" in col_norm or col_norm in ["pat_mar_stat", "emp_st_code", "pat_rel_code", "cpt_code", "provider_id"]:
                        if col_norm not in RELATIONAL_POOLS: 
                            RELATIONAL_POOLS[col_norm] = []
                        if val not in RELATIONAL_POOLS[col_norm]: 
                            RELATIONAL_POOLS[col_norm].append(val)
                            
                table_rows.append(row_data)

            df_table = pd.DataFrame(table_rows)
            SESSION_GENERATED_DATA[table_key] = df_table

            chunk_response = {
                "table_name": table_key,
                "status": "Generated ✨",
                "preview": df_table.head(3).to_dict(orient="records")
            }
            yield f"data: {json.dumps(chunk_response)}\n\n"

    return StreamingResponse(event_streamer(), media_type="text/event-stream")

@app.get("/api/dynamic/download-zip")
async def download_consolidated_zip():
    if not SESSION_GENERATED_DATA:
        raise HTTPException(status_code=400, detail="Data cache buffer registers are currently unallocated.")
        
    zip_stream = io.BytesIO()
    with zipfile.ZipFile(zip_stream, "a", zipfile.ZIP_DEFLATED, False) as zip_file:
        for table_name, df_matrix in SESSION_GENERATED_DATA.items():
            zip_file.writestr(f"{table_name}_synthetic_dataset.csv", df_matrix.to_csv(index=False))
            
    zip_stream.seek(0)
    return StreamingResponse(zip_stream, media_type="application/x-zip-compressed", headers={"Content-Disposition": "attachment; filename=synthetic_database_output.zip"})





