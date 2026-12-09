import argparse
from pathlib import Path

from agent.workflow import run_sales_agent


def main():
    parser = argparse.ArgumentParser(description="Ask the Sales Forecasting Assistant a question.")
    parser.add_argument("question", nargs="?", help="Sales question to answer.")
    args = parser.parse_args()
    question = args.question or input("Ask a sales question: ")
    log = Path(__file__).resolve().parent / "logs" / "agent_execution.jsonl"
    try:
        result = run_sales_agent(question, log_path=log)
    except ValueError as error:
        parser.error(str(error))
    print(result["answer"])


if __name__ == "__main__":
    main()
