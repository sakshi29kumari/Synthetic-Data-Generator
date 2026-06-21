from langgraph.graph import StateGraph, END

from graph.state import GenState

from graph.nodes import (
    planner_agent,
    recipe_agent,
    generator,
    validator_agent,
    critic_agent,
    persist
)

def route_after_critic(state):
    request = state.get("request", {})
    if "custom_schema" in request or state.get("status") == "validated" or state.get("retry_count", 0) >= 1:
        return "persist"
    if state["status"] == "validated":
        return "persist"
    if state["retry_count"] >= 3:
        return "persist"
    return "generator"

graph = StateGraph(GenState)

graph.add_node("planner", planner_agent)
graph.add_node("recipe", recipe_agent)
graph.add_node("generator", generator)
graph.add_node("validator", validator_agent)
graph.add_node("critic", critic_agent)
graph.add_node("persist", persist)

graph.set_entry_point("planner")
graph.add_edge("planner", "recipe")
graph.add_edge("recipe", "generator")
graph.add_edge("generator", "validator")
graph.add_edge("validator", "critic")
graph.add_conditional_edges(
    "critic",
    route_after_critic,
    {
        "persist": "persist",
        "generator": "generator"
    }
)
graph.add_edge("persist", END)
app = graph.compile()