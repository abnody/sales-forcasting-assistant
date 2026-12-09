
from typing import TypedDict, List, Dict, Any

from langgraph.graph import StateGraph, START, END

from retrieve import search_sales_documents


# 1. Define the workflow state
class RAGState(TypedDict):
    question: str
    search_results: List[Dict[str, Any]]
    answer: str
    sources: List[Dict[str, Any]]


# 2. Retrieve relevant sales documents
def retrieve_node(state: RAGState):

    response = search_sales_documents(
        state["question"],
        top_k=5
    )

    if response["status"] != "success":
        return {
            "search_results": [],
            "answer": "No relevant information found.",
            "sources": []
        }

    return {
        "search_results": response["result"]
    }


# 3. Format the retrieved information
def generate_node(state: RAGState):

    results = state.get("search_results", [])

    if not results:
        return {
            "answer": (
                "I couldn't find relevant information "
                "in the sales documents."
            ),
            "sources": []
        }

    answer_parts = []
    sources = []

    for index, item in enumerate(results, start=1):

        answer_parts.append(
            f"Result {index}:\n{item['content']}"
        )

        sources.append({
            "source": item["source"],
            "page": item["page"]
        })

    answer = (
        "Relevant information from sales documents:\n\n"
        + "\n\n".join(answer_parts)
    )

    return {
        "answer": answer,
        "sources": sources
    }


# 4. Build LangGraph workflow
workflow = StateGraph(RAGState)

workflow.add_node("retrieve", retrieve_node)
workflow.add_node("generate", generate_node)

workflow.add_edge(START, "retrieve")
workflow.add_edge("retrieve", "generate")
workflow.add_edge("generate", END)

rag_agent = workflow.compile()


# 5. Main function
def generate_answer(question):
    """Retrieve and format relevant sales information without an API."""

    result = rag_agent.invoke({
        "question": question,
        "search_results": [],
        "answer": "",
        "sources": []
    })

    return result["answer"]


# 6. Run independently for testing
if __name__ == "__main__":

    question = input("Ask a question about sales: ")

    result = rag_agent.invoke({
        "question": question,
        "search_results": [],
        "answer": "",
        "sources": []
    })

    print("\nGenerated Answer:\n")
    print(result["answer"])

    print("\nSources:\n")

    for source in result["sources"]:
        print(
            f"File: {source['source']} | "
            f"Page: {source['page']}"
        )
