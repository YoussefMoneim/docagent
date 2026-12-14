import os

from langgraph.graph import END, START, StateGraph

from .core import State, classify, extract, next_step, recover, route, validate
from .local_llm import Unavailable, predict_label

builder = StateGraph(State)
builder.add_sequence([classify, extract, validate])


def recover_fields(state):
    if os.getenv("DOCTRIAGE_RECOVERY") != "local-llm":
        return {**recover(state), "engine": "nearest-neighbour"}
    # Bound inference to one unfamiliar line. Unresolved lines remain blocking.
    attempted = False

    def once(label):
        nonlocal attempted
        if attempted:
            return None
        attempted = True
        return predict_label(label)

    try:
        output = recover(state, once)
        return {**output, "engine": "local-llm" if attempted else "no candidate"}
    except Unavailable:
        return {
            "suggested": [],
            "engine": "unavailable",
            "parsing": [*state["parsing"], "Local model unavailable. Review manually."],
        }


builder.add_node("recover", recover_fields)
builder.add_node(route)
builder.add_conditional_edges(
    "validate", next_step, {"recover": "recover", "route": "route"}
)
builder.add_edge("recover", "validate")
builder.add_edge(START, "classify")
builder.add_edge("route", END)
workflow = builder.compile()
