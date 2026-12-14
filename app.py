"""Web UI for the Talent Market Scout agent.

Run with:  python app.py   then open http://127.0.0.1:5000
"""
from flask import Flask, Response, abort, jsonify, render_template, request

from scout import service
from scout.report import to_markdown

app = Flask(__name__)
MAX_REQUEST_CHARS = 300
MAX_ANSWER_CHARS = 1000


def _text_field(name: str) -> str:
    data = request.get_json(silent=True) or {}
    return str(data.get(name) or "").strip()


def _error(message: str, status: int):
    return jsonify(error=message), status


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/runs")
def create_run():
    text = _text_field("request")
    if not text:
        return _error("Enter a role and a location, for example 'Data Analyst, Bangalore'.", 400)
    if len(text) > MAX_REQUEST_CHARS:
        return _error(f"Keep the request under {MAX_REQUEST_CHARS} characters.", 400)
    return jsonify(service.start_run(text))


@app.post("/api/runs/<run_id>/answer")
def answer_run(run_id: str):
    answer = (_text_field("answer") or "No preference given")[:MAX_ANSWER_CHARS]
    try:
        return jsonify(service.answer_run(run_id, answer))
    except KeyError:
        return _error("This search was not found. Start a new one.", 404)
    except ValueError as exc:
        return _error(str(exc), 409)


@app.get("/api/runs/<run_id>")
def get_run(run_id: str):
    view = service.get_run(run_id)
    if view is None:
        return _error("This search was not found.", 404)
    return jsonify(view)


@app.get("/api/runs/<run_id>/markdown")
def download_markdown(run_id: str):
    view = service.get_run(run_id)
    if view is None or not view["brief"]:
        abort(404)
    return Response(
        to_markdown(view["brief"]),
        mimetype="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="brief-{run_id[:8]}.md"'},
    )


if __name__ == "__main__":
    app.run(debug=True)
