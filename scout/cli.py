"""Command-line runner. Handles the clarifying pause by asking in the terminal and resuming.

Usage:
    python -m scout.cli "Data Analyst, Bangalore"
    python -m scout.cli "Engineer, Texas" --out samples
"""
import argparse
import json
import re
import uuid
from pathlib import Path

from langgraph.types import Command

from .graph import build_graph
from .report import to_markdown


def run(request: str, answer_source=input) -> tuple[dict, list[dict]]:
    app = build_graph()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    result = app.invoke({"request": request}, config)
    asked: list[dict] = []

    while "__interrupt__" in result:            # the graph paused for clarification
        payload = result["__interrupt__"][0].value
        questions = payload["questions"]
        print("\nThe agent needs a little more detail:")
        for i, question in enumerate(questions, 1):
            print(f"  {i}. {question}")
        answer = answer_source("\n> ").strip() or "No preference"
        asked.append({"questions": questions, "answer": answer})
        result = app.invoke(Command(resume=answer), config)   # same thread, same point

    return result, asked


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Talent Market Scout agent")
    parser.add_argument("request", help='Hiring request, e.g. "Data Analyst, Bangalore"')
    parser.add_argument("--out", default="samples", help="Directory for brief.json and brief.md")
    args = parser.parse_args(argv)

    result, asked = run(args.request)
    brief = result["brief"]

    out_dir = Path(args.out) / _slug(args.request)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "brief.json").write_text(json.dumps(brief, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "brief.md").write_text(to_markdown(brief), encoding="utf-8")
    (out_dir / "clarifications.json").write_text(json.dumps(asked, indent=2), encoding="utf-8")
    print(f"\nWrote {out_dir}/brief.json and brief.md")


if __name__ == "__main__":
    main()
