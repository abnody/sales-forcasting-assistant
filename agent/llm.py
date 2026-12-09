import json
import os
from pathlib import Path

from dotenv import dotenv_values
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langchain_ollama import ChatOllama

from .prompts import SALES_ASSISTANT_PROMPT
from .tools import SALES_TOOLS, run_tool


ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
DEFAULT_MODEL = "gpt-5.4-mini"


def create_chat_model() -> ChatOpenAI | ChatOllama:
    local = dotenv_values(ENV_FILE, interpolate=False)
    provider = os.environ.get("LLM_PROVIDER", local.get("LLM_PROVIDER") or "ollama").strip().lower()
    if provider == "ollama":
        return ChatOllama(
            model=os.environ.get("OLLAMA_MODEL", local.get("OLLAMA_MODEL") or "qwen3:4b-instruct"),
            base_url="http://127.0.0.1:11434",
            temperature=0,
            num_ctx=4096,
        )
    if provider != "openai":
        raise ValueError("LLM_PROVIDER must be ollama or openai.")
    api_key = os.environ.get("OPENAI_API_KEY", local.get("OPENAI_API_KEY") or "").strip()
    if not api_key:
        raise ValueError("Set OPENAI_API_KEY in the project .env or the environment.")

    model = os.environ.get("OPENAI_MODEL", local.get("OPENAI_MODEL") or "").strip()
    return ChatOpenAI(
        api_key=api_key,
        model=model or DEFAULT_MODEL,
        use_responses_api=True,
        timeout=30,
    )


def bind_sales_tools(model):
    if isinstance(model, ChatOllama):
        return model.bind_tools(SALES_TOOLS)
    return model.bind_tools(SALES_TOOLS, strict=False, parallel_tool_calls=False)


def ask_sales_assistant(question: str) -> str:
    """Answer a question with one round of validated sales tool calls."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("The sales question must be a non-empty string.")

    # Local validation remains strict while the API schema keeps optional fields such as top_k.
    provider = create_chat_model()
    model = bind_sales_tools(provider)
    messages = [SystemMessage(content=SALES_ASSISTANT_PROMPT), HumanMessage(content=question.strip())]
    decision = model.invoke(messages)
    if decision.invalid_tool_calls:
        raise RuntimeError("OpenAI returned an unreadable tool call.")
    if not decision.tool_calls:
        return decision.text

    outputs = [
        ToolMessage(
            content=json.dumps(run_tool(call["name"], call["args"]), ensure_ascii=False),
            name=call["name"],
            tool_call_id=call["id"],
        )
        for call in decision.tool_calls
    ]
    follow_up = [*messages, decision, *outputs]
    if isinstance(provider, ChatOllama):
        return provider.invoke(follow_up).text
    return model.invoke(follow_up, tool_choice="none").text


if __name__ == "__main__":
    print(ask_sales_assistant(input("Ask a sales question: ")))
