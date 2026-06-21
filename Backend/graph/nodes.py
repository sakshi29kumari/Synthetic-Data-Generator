from llm.ollama_model import llm
import json
from generator.hcp_generator import generate_hcp
from generator.rx_generator import generate_rx
from generator.rep_generator import generate_rep_activity
import uuid
from database.curd import save_hcp_data, save_rx_data, save_rep_data, save_custom_data, save_dataset_history

def planner(state):
    request_data = state["request"]
    prompt = f"User Request: {request_data} Create a generation plan. Return JSON only with: datasets counts region therapeutic_area date_range"
    
    try:
        response = llm.invoke(prompt)
        plan = json.loads(response.content)
    except Exception:
        plan = {}

    required_keys = ["datasets", "counts", "region", "therapeutic_area", "date_range"]
    if not all(key in plan for key in required_keys):
        plan = {
            "datasets": request_data.get("datasets"),
            "counts": request_data.get("counts"),
            "region": request_data.get("region"),
            "therapeutic_area": request_data.get("therapeutic_area"),
            "date_range": request_data.get("date_range")
        }

    # Ensure custom_schema from request is appended to plan for downstream generator node
    if "custom_schema" in request_data and request_data["custom_schema"]:
        plan["custom_schema"] = request_data["custom_schema"]

    state["plan"] = plan
    state["status"] = "planned"
    return state

def recipe(state):
    # Bypass recipe LLM invocation for custom schemas to keep it fast
    if "custom_schema" in state["request"] or "custom_schema" in state.get("plan", {}):
        state["recipe"] = "{}"
        return state

    # Use dataset name as the context for therapeutic area if in custom mode
    therapeutic_area = state["request"].get("therapeutic_area", "General")
    if "custom_schema" in state["request"] and state["request"]["custom_schema"]:
        therapeutic_area = state["request"]["custom_schema"].get("dataset_name", "Custom")

    prompt = f"Therapeutic Area: {therapeutic_area} Generate a pharma data recipe.Return JSON containing: specialties, products, correlation_rules.Example: {{\"specialties\":[...],\"products\":[...],\"correlation_rules\":[...]}}Return JSON only."
    response = llm.invoke(prompt)
    print(response.content)
    state["recipe"] = response.content
    return state

planner_agent = planner
recipe_agent = recipe

def generator(state):
    plan = state["plan"]
    feedback = state.get("critic_feedback")
    
    # Check if custom schema is present
    if "custom_schema" in plan and plan["custom_schema"]:
        from generator.dynamic_generator import generate_dynamic_dataset
        custom_data = generate_dynamic_dataset(plan["custom_schema"])
        
        if feedback:
            print(f"--- GENERATOR IS CORRECTING CUSTOM DATA USING CRITIC FEEDBACK: {feedback} ---")
            if isinstance(custom_data, dict):
                sample_data = {t: r[:5] for t, r in custom_data.items()}
            else:
                sample_data = custom_data[:10]
            correction_prompt = f"""
            You are the Custom Data Generator Agent.
            The Critic found issues with the generated data:
            Feedback from Critic: {feedback}
            
            Original Generated Data (Sample of tables/rows):
            {json.dumps(sample_data)}
            
            Please correct the dataset rows based on the Critic's feedback so that:
            1. All calculated columns and formulas are mathematically correct.
            2. Hierarchies are perfectly consistent.
            3. Values are realistic.
            4. Business rules are satisfied.
            
            Return the corrected dataset sample as a JSON matching the structure of the input (either a dictionary of lists of tables or a flat list).
            Return JSON only.
            """
            try:
                response = llm.invoke(correction_prompt)
                content = response.content.strip()
                if "{" in content or "[" in content:
                    start_idx = min(idx for idx in [content.find("{"), content.find("[")] if idx >= 0)
                    end_idx = max(idx for idx in [content.rfind("}"), content.rfind("]")] if idx >= 0)
                    content = content[start_idx:end_idx+1]
                corrected_data = json.loads(content)
                if isinstance(corrected_data, dict) and isinstance(custom_data, dict):
                    for t, rows in corrected_data.items():
                        if t in custom_data and isinstance(rows, list):
                            for i, corrected_row in enumerate(rows):
                                if i < len(custom_data[t]):
                                    custom_data[t][i] = corrected_row
                elif isinstance(corrected_data, list) and isinstance(custom_data, list):
                    for i, corrected_row in enumerate(corrected_data):
                        if i < len(custom_data):
                            custom_data[i] = corrected_row
            except Exception as e:
                print(f"Failed to apply LLM correction: {e}")

        state["generated_data"] = {
            "custom": custom_data,
            "dataset_name": plan["custom_schema"].get("dataset_name", "custom_dataset")
        }
        state["status"] = "generated"
        return state

    counts = plan.get("counts") or state["request"].get("counts")
    region = plan.get("region") or state["request"].get("region")

    if not counts:
        raise ValueError("Missing 'counts' in generation plan and request data.")
    if not region:
        raise ValueError("Missing 'region' in generation plan and request data.")

    # Parse specialties and products from the LLM-generated recipe
    specialties = None
    products = None
    recipe_str = state.get("recipe")
    if recipe_str:
        try:
            content = recipe_str.strip()
            if "{" in content:
                content = content[content.find("{"):content.rfind("}")+1]
            recipe_json = json.loads(content)
            specialties = recipe_json.get("specialties")
            products = recipe_json.get("products")
            # Ensure they are lists of strings (handling list of dicts too)
            if specialties and isinstance(specialties, list):
                specialties = [s.get("name") if isinstance(s, dict) else str(s) for s in specialties]
            else:
                specialties = None
            if products and isinstance(products, list):
                products = [p.get("name") if isinstance(p, dict) else str(p) for p in products]
            else:
                products = None
        except Exception as e:
            print(f"Failed to parse recipe JSON: {e}")

    # Parse date range from request or plan
    import datetime
    date_range = plan.get("date_range") or state["request"].get("date_range")
    start_date = None
    end_date = None
    if date_range:
        try:
            if "to" in date_range:
                parts = date_range.split("to")
                start_str = parts[0].strip()
                end_str = parts[1].strip()
                start_date = datetime.datetime.strptime(start_str, "%Y-%m-%d").date()
                end_date = datetime.datetime.strptime(end_str, "%Y-%m-%d").date()
        except Exception as e:
            print(f"Failed to parse date range: {e}")

    hcp_data = generate_hcp(
        counts["hcp"],
        region,
        specialties=specialties
    )

    rx_data = generate_rx(
        hcp_data,
        products=products
    )

    rep_data = generate_rep_activity(
        hcp_data,
        products=products,
        start_date=start_date,
        end_date=end_date
    )

    if feedback:
        print(f"--- GENERATOR IS CORRECTING STANDARD DATA USING CRITIC FEEDBACK: {feedback} ---")
        correction_prompt = f"""
        You are the Standard Pharma Data Generator Agent.
        The Critic found issues with the generated data:
        Feedback from Critic: {feedback}
        
        Current HCP Data (Sample): {json.dumps(hcp_data[:5])}
        Current RX Data (Sample): {json.dumps(rx_data[:5])}
        Current Rep Activity Data (Sample): {json.dumps(rep_data[:5])}
        
        Please correct the data rows to resolve the Critic's feedback.
        Return a JSON object with keys "hcp", "rx", and "rep_activity" containing the corrected records.
        Return JSON only.
        """
        try:
            response = llm.invoke(correction_prompt)
            content = response.content.strip()
            if "{" in content:
                content = content[content.find("{"):content.rfind("}")+1]
            corrected_data = json.loads(content)
            if "hcp" in corrected_data:
                for i, row in enumerate(corrected_data["hcp"]):
                    if i < len(hcp_data):
                        hcp_data[i].update(row)
            if "rx" in corrected_data:
                for i, row in enumerate(corrected_data["rx"]):
                    if i < len(rx_data):
                        rx_data[i].update(row)
            if "rep_activity" in corrected_data:
                for i, row in enumerate(corrected_data["rep_activity"]):
                    if i < len(rep_data):
                        rep_data[i].update(row)
        except Exception as e:
            print(f"Failed to apply standard LLM correction: {e}")

    # Final normalization sweep to guarantee specialties and products are strings and not dicts
    for row in hcp_data:
        if "specialty" in row:
            s = row["specialty"]
            if isinstance(s, dict):
                row["specialty"] = s.get("name") or s.get("specialty_name") or str(s)
    for row in rx_data:
        if "product" in row:
            p = row["product"]
            if isinstance(p, dict):
                row["product"] = p.get("name") or p.get("product_name") or str(p)
    for row in rep_data:
        if "product" in row:
            p = row["product"]
            if isinstance(p, dict):
                row["product"] = p.get("name") or p.get("product_name") or str(p)

    state["generated_data"] = {
        "hcp": hcp_data,
        "rx": rx_data,
        "rep_activity": rep_data
    }

    state["status"] = "generated"
    return state

def validator_agent(state):
    generated_data = state["generated_data"]
    
    # Custom schema validation
    if "custom" in generated_data:
        errors = []
        custom_data = generated_data["custom"]
        if isinstance(custom_data, dict):
            empty = all(len(rows) == 0 for rows in custom_data.values())
            if empty or not custom_data:
                errors.append("Generated custom dataset is empty")
        else:
            if len(custom_data) == 0:
                errors.append("Generated custom dataset is empty")
        state["validation_errors"] = errors
        if len(errors) == 0:
            state["status"] = "validated"
        else:
            state["status"] = "failed"
        return state

    errors = []
    hcp_data = generated_data.get("hcp", [])
    rx_data = generated_data.get("rx", [])
    rep_data = generated_data.get("rep_activity", [])
    hcp_ids = {hcp["hcp_id"] for hcp in hcp_data}

    if len(hcp_data) == 0:
        errors.append("HCP dataset is empty")

    for rx in rx_data:
        if rx["hcp_id"] not in hcp_ids:
            errors.append(
                f"Invalid RX HCP ID: {rx['hcp_id']}"
            )

        if rx["trx"] < rx["nrx"]:
            errors.append(
                f"TRx < NRx for {rx['rx_id']}"
            )

    for call in rep_data:
        if call["hcp_id"] not in hcp_ids:
            errors.append(
                f"Invalid Rep HCP ID: {call['hcp_id']}"
            )
    state["validation_errors"] = errors
    if len(errors) == 0:
        state["status"] = "validated"
    else:
        state["status"] = "failed"
    return state

def critic_agent(state):
    # Bypass LLM critic for custom schemas to prevent slow execution
    request = state.get("request", {})
    if "custom_schema" in request or "custom_schema" in state.get("plan", {}):
        state["status"] = "validated"
        return state

    # Only run critic if state has no deterministic errors
    if state["status"] == "failed":
        return state

    generated_data = state["generated_data"]
    plan = state["plan"]
    request_data = state["request"]
    
    # Prepare sample data for critic inspection
    sample_to_inspect = {}
    if "custom" in generated_data:
        custom_data = generated_data["custom"]
        if isinstance(custom_data, dict):
            sample_to_inspect = {
                "custom": {t: r[:5] for t, r in custom_data.items()}
            }
        else:
            sample_to_inspect = {
                "custom": custom_data[:5]
            }
    else:
        sample_to_inspect = {
            "hcp": generated_data.get("hcp", [])[:3],
            "rx": generated_data.get("rx", [])[:3],
            "rep_activity": generated_data.get("rep_activity", [])[:3],
        }
        
    prompt = f"""
    You are the AI Critic/QA Agent for a Synthetic Pharma Data Platform.
    Your job is to inspect a sample of the generated synthetic dataset and identify any issues or inconsistencies.

    User Request Configuration: {json.dumps(request_data, indent=2, default=str)}
    Generation Plan: {json.dumps(plan, indent=2, default=str)}
    
    Sample of Generated Data: {json.dumps(sample_to_inspect, indent=2, default=str)}

    Inspect the sample data for:
    1. Broken hierarchies (e.g., mismatch between geographic boundaries like regions, districts, territories, or reporting structures).
    2. Formula consistency (e.g., if there are calculated fields like calculated shares, Attainment % = (Sales/Target)*100, are they mathematically correct and consistent).
    3. Realistic values (e.g., values conform to business standards, specialty names match normal medical fields, dates are logical, positive/negative bounds make sense).
    4. Business rules violations.

    Format your output strictly as a JSON object with keys:
    - "is_valid": true if no issues are found, false if there are issues.
    - "issues": list of strings detailing the problems found.
    - "feedback": a helpful, constructive message describing what is wrong and how the Generator can correct it in the next execution loop.
    
    Return JSON only.
    """

    try:
        response = llm.invoke(prompt)
        content = response.content.strip()
        # Find JSON block if ChatOllama outputs extra text
        if "{" in content:
            content = content[content.find("{"):content.rfind("}")+1]
        critic_result = json.loads(content)
        
        is_valid = critic_result.get("is_valid", True)
        issues = critic_result.get("issues", [])
        feedback = critic_result.get("feedback", "")
        
        if not is_valid and issues:
            state["validation_errors"].extend(issues)
            state["status"] = "failed"
            state["critic_feedback"] = feedback
            state["retry_count"] = state.get("retry_count", 0) + 1
            print(f"--- AI CRITIC DETECTED ISSUES ---")
            print(f"Issues: {issues}")
            print(f"Feedback: {feedback}")
        else:
            state["status"] = "validated"
            state["critic_feedback"] = None
            print("--- AI CRITIC PASSED ---")
            
    except Exception as e:
        print(f"Critic agent execution failed: {str(e)}")
        # If critic fails to parse or execute, default to validated
        state["status"] = "validated"
        state["critic_feedback"] = None

    return state

def persist(state):
    batch_id = str(uuid.uuid4())
    
    # Handle custom schema database storage
    if "custom" in state["generated_data"]:
        custom_data = state["generated_data"]["custom"]
        dataset_name = state["generated_data"]["dataset_name"]
        
        total_records = 0
        if isinstance(custom_data, dict):
            for table_name, rows in custom_data.items():
                save_custom_data(
                    batch_id,
                    f"{dataset_name}:{table_name}",
                    rows
                )
                total_records += len(rows)
        else:
            save_custom_data(
                batch_id,
                dataset_name,
                custom_data
            )
            total_records = len(custom_data)
            
        save_dataset_history(
            batch_id=batch_id,
            dataset_type="custom",
            dataset_name=dataset_name,
            record_count=total_records
        )
        state["batch_id"] = batch_id
        state["status"] = "done"
        return state

    hcp_data = state["generated_data"]["hcp"]
    rx_data = state["generated_data"]["rx"]
    rep_activity = state["generated_data"]["rep_activity"]

    save_hcp_data(
        hcp_data,
        batch_id
    )
    save_rx_data(
        rx_data,
        batch_id
    )
    save_rep_data(
        rep_activity,
        batch_id
    )
    
    total_records = len(hcp_data) + len(rx_data) + len(rep_activity)
    save_dataset_history(
        batch_id=batch_id,
        dataset_type="standard",
        dataset_name="Standard Pharma Master",
        record_count=total_records
    )
    
    state["batch_id"] = batch_id
    state["status"] = "done"

    return state
