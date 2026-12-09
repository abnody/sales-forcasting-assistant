"""Capture real screenshots of the running Streamlit app into docs/screenshots/.

Requires the app to be running (python -m streamlit run app.py --server.headless true)
with a working LLM (Ollama by default). Uses Playwright with the system Microsoft Edge,
so no browser download is needed:

    python tests/capture_screenshots.py [--url http://localhost:8501] [--channel msedge]

Each scenario opens a fresh browser session, types the question into the real chat input,
waits for the real agent to finish and saves a screenshot. The assistant replies are also
saved to docs/screenshots/captured_answers.json so the documentation can quote them exactly.
"""

import argparse
import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "screenshots"
VIEWPORT = {"width": 1280, "height": 1500}

FORECAST = ("Forecast daily units sold for product P0001 at store S001 on 2024-02-01. Season Winter, "
            "inventory 300, price 50, discount 10, competitor price 55, holiday promotion 1.")
SCENARIOS = [
    ("ml_prediction", [FORECAST]),
    ("rag_search", ["What should a monthly sales report include?"]),
    ("graph_stores_for_product", ["Which stores sold product P0001?"]),
    ("graph_store_regions", ["Which region does store S001 operate in?"]),
    ("graph_promotion_stores", ["Which stores participated in holiday promotions?"]),
    # Captured from a second app instance whose NEO4J_URI points at a closed port:
    ("graph_database_unavailable", ["Which stores sold product P0001?"]),
    ("multi_tool", [FORECAST + " Also, according to the sales policy, what should a monthly sales report include?"]),
    ("missing_inputs_clarification", ["Forecast sales for next week."]),
    ("invalid_product_error", ["Forecast units sold for product P0999 at store S001 on 2024-02-01. Season Winter, "
                               "inventory 300, price 50, discount 10, competitor price 55, holiday promotion 0."]),
    ("chat_history", ["What should a monthly sales report include?", "Which of those items does the forecast tool help with?"]),
]


def wait_until_idle(page, previous_assistants, timeout=300):
    deadline = time.time() + timeout
    while time.time() < deadline:
        assistants = page.locator('[data-testid="stChatMessageAvatarAssistant"]').count()
        busy = page.locator('[data-testid="stSpinner"]').count() > 0
        if assistants > previous_assistants and not busy:
            page.wait_for_timeout(1500)  # let the final rerun paint
            return
        page.wait_for_timeout(500)
    raise TimeoutError("The assistant did not answer in time.")


def ask(page, question):
    before = page.locator('[data-testid="stChatMessageAvatarAssistant"]').count()
    box = page.locator('[data-testid="stChatInputTextArea"]')
    box.fill(question)
    box.press("Enter")
    page.wait_for_timeout(1000)
    wait_until_idle(page, before)


def expand_all(page):
    for header in page.locator('[data-testid="stExpander"] summary').all():
        header.click()
        page.wait_for_timeout(300)


def answers(page):
    return [item.inner_text() for item in page.locator('[data-testid="stChatMessage"]').all()]


def render_pytest_log(channel):
    """Screenshot logs/pytest.log as a terminal-style page (pytest_results.png).

    The text is the unmodified log; only the long warnings section is collapsed to one line
    (it remains complete in logs/pytest.log).
    """
    import html
    lines = (ROOT / "logs" / "pytest.log").read_text(encoding="utf-8-sig").splitlines()
    start = next(i for i, line in enumerate(lines) if "warnings summary" in line)
    # The short summary only appears when something did not pass; otherwise stop at the final result line.
    end = next((i for i, line in enumerate(lines) if "short test summary info" in line),
               next(i for i in range(len(lines) - 1, -1, -1) if lines[i].startswith("=")))
    shown = lines[:start] + [f"[... {end - start} lines of 'warnings summary' omitted here; full text in logs/pytest.log ...]"] + lines[end:]
    colours = {"PASSED": "#5fd068", "SKIPPED": "#e5c07b", "FAILED": "#ff6b6b", "BLOCKED": "#e5c07b"}

    def paint(line):
        text = html.escape(line)
        for word, colour in colours.items():
            text = text.replace(word, f'<b style="color:{colour}">{word}</b>')
        return text

    body = "\n".join(paint(line) for line in shown)
    page_html = (
        "<html><body style='margin:0;background:#0c0c0c;color:#cccccc;font:12px Consolas,monospace'>"
        "<div style='background:#1f1f1f;color:#9cdcfe;padding:8px 14px;font:13px Segoe UI'>"
        "PS&gt; $env:RUN_LIVE_LLM='1'; python -m pytest -v &nbsp;&nbsp;— rendered from logs/pytest.log (actual run)</div>"
        f"<pre style='margin:0;padding:10px 14px;white-space:pre-wrap'>{body}</pre></body></html>"
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=channel)
        page = browser.new_page(viewport={"width": 1400, "height": 900})
        page.set_content(page_html)
        page.screenshot(path=OUT / "pytest_results.png", full_page=True)
        tail = page.locator("pre")
        box = tail.bounding_box()
        page.set_viewport_size({"width": 1400, "height": int(box["y"] + box["height"]) + 10})
        page.screenshot(path=OUT / "pytest_summary.png",
                        clip={"x": 0, "y": max(0, box["y"] + box["height"] - 260), "width": 1400, "height": 270})
        browser.close()
    print("saved pytest_results.png and pytest_summary.png")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8501")
    parser.add_argument("--channel", default="msedge")
    parser.add_argument("--only", nargs="*", help="Scenario names to capture")
    parser.add_argument("--pytest-log", action="store_true", help="Only render logs/pytest.log to pytest_results.png")
    args = parser.parse_args()
    if args.pytest_log:
        OUT.mkdir(parents=True, exist_ok=True)
        render_pytest_log(args.channel)
        return
    OUT.mkdir(parents=True, exist_ok=True)
    record_file = OUT / "captured_answers.json"
    captured = json.loads(record_file.read_text(encoding="utf-8")) if record_file.exists() else {}

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=args.channel)

        def fresh_page():
            page = browser.new_page(viewport=VIEWPORT)
            page.goto(args.url)
            page.wait_for_selector('[data-testid="stChatInputTextArea"]', timeout=120_000)
            page.wait_for_timeout(1500)
            return page

        if not args.only or "streamlit_home" in args.only:
            page = fresh_page()
            page.screenshot(path=OUT / "streamlit_home.png")
            page.close()
            print("saved streamlit_home.png")

        for name, questions in SCENARIOS:
            if args.only and name not in args.only:
                continue
            if name == "graph_database_unavailable" and not args.only:
                continue  # needs the separate instance; run with --only and --url
            page = fresh_page()
            started = time.time()
            for question in questions:
                ask(page, question)
            expand_all(page)
            page.screenshot(path=OUT / f"{name}.png")
            captured[name] = {"questions": questions, "messages": answers(page),
                              "seconds": round(time.time() - started, 1)}
            print(f"saved {name}.png ({captured[name]['seconds']} s)")
            if name == "chat_history":
                page.get_by_role("button", name="New chat").click()
                page.wait_for_timeout(2500)
                page.screenshot(path=OUT / "new_chat_reset.png")
                print("saved new_chat_reset.png")
            page.close()
        browser.close()
    record_file.write_text(json.dumps(captured, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
