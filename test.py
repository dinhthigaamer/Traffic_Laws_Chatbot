from typing_extensions import TypedDict
from langgraph.graph import StateGraph, START, END


# define state schema
class State(TypedDict):
    question: str
    answer: str

# define the first node


def process_question(state: State):
    print(f"Processing question: {state['question']}")

    return {
        "question": state["question"]
    }

# define the second node


def generate_answer(state: State):
    print(f"Generating answer for question: {state['question']}")

    return {
        "answer": f"Answer to '{state['question']}'"
    }


def check_answer(state: State):
    if len(state["answer"]) < 50:
        return "expand"

    return "finish"


def expand_answer(state: State):
    return {
        "answer": state["answer"] + "Omg, Omg, Omg"
    }


# Build the state graph
builder = StateGraph(state_schema=State)

builder.add_node("process_question", process_question)
builder.add_node("generate_answer", generate_answer)
builder.add_node("expand", expand_answer)

# builder.add_edge(START, "process_question")
# builder.add_edge("process_question", "generate_answer")
# builder.add_edge("generate_answer", END)

builder.add_edge(START, "generate_answer")
builder.add_conditional_edges(
    "generate_answer",
    check_answer,
    {
        "expand": "expand",
        "finish": END
    }
)

builder.add_edge("expand", END)

graph = builder.compile()

result = graph.invoke({
    "question": "What is LangGraph?",
    "answer": "UwU"
})

# Output: {'question': 'What is LangGraph?', 'answers': "Answer to 'What is LangGraph?'"}
print(result)
