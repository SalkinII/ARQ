"""
Minimal Flask UI to list, view, render, and edit ARQ toy prompts.

Usage:
  python scripts/arq_prompt_ui.py
Then open http://localhost:5004
"""

from __future__ import annotations

import json
import os
import urllib.request
import urllib.error
from pathlib import Path
from typing import Dict, Any, List

from flask import Flask, request, redirect, url_for, render_template_string


REPO_ROOT = Path(__file__).resolve().parent.parent
PROMPTS_PATH = REPO_ROOT / "arq-toy-prompts.json"
LOG_PATH = REPO_ROOT / ".cursor" / "debug.log"
DEFAULT_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "llama3:8b")


app = Flask(__name__)


def agent_log(hypothesis_id: str, location: str, message: str, data: Dict[str, Any]) -> None:
  payload = {
    "sessionId": "debug-session",
    "runId": "arq-ui",
    "hypothesisId": hypothesis_id,
    "location": location,
    "message": message,
    "data": data,
    "timestamp": int(__import__("time").time() * 1000),
  }
  try:
    with LOG_PATH.open("a", encoding="utf-8") as f:
      f.write(json.dumps(payload) + "\n")
  except Exception:
    # logging must never break the UI
    pass


def load_prompts() -> Dict[str, Any]:
  if not PROMPTS_PATH.exists():
    raise FileNotFoundError(f"Prompts file not found: {PROMPTS_PATH}")
  data = json.loads(PROMPTS_PATH.read_text(encoding="utf-8"))
  prompts = {}
  for p in data.get("prompts", []):
    prompts[p["id"]] = p
  # region agent log
  agent_log("H1", "arq_prompt_ui.py:load_prompts", "loaded_prompts", {"count": len(prompts), "path": str(PROMPTS_PATH)})
  # endregion
  return prompts


def save_prompts(prompts: Dict[str, Any]) -> None:
  payload = {"prompts": list(prompts.values())}
  PROMPTS_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
  # region agent log
  agent_log("H2", "arq_prompt_ui.py:save_prompts", "saved_prompts", {"count": len(prompts), "path": str(PROMPTS_PATH)})
  # endregion


def render_prompt_text(p: Dict[str, Any]) -> str:
  arq_json = json.dumps(p.get("arq", {}), indent=2)
  parts: List[str] = []
  if p.get("preamble"):
    parts.append(p["preamble"].strip())
    parts.append("")
  parts.append("## ARQ Structured Query")
  parts.append("```json")
  parts.append(arq_json)
  parts.append("```")
  parts.append("")
  parts.append("## Task")
  parts.append(p.get("task", "").strip())
  rendered = "\n".join(parts).strip()
  # region agent log
  agent_log("H3", "arq_prompt_ui.py:render_prompt_text", "rendered_prompt", {"id": p.get("id"), "length": len(rendered)})
  # endregion
  return rendered


def call_ollama(prompt_text: str, base_url: str, model: str) -> Dict[str, Any]:
  payload = json.dumps({
    "model": model,
    "prompt": prompt_text,
    "stream": False,
  }).encode("utf-8")
  req = urllib.request.Request(
    url=base_url.rstrip("/") + "/api/generate",
    data=payload,
    headers={"Content-Type": "application/json"},
    method="POST",
  )
  try:
    with urllib.request.urlopen(req, timeout=300) as resp:
      raw_bytes = resp.read()
      raw_text = raw_bytes.decode("utf-8", errors="replace")
      try:
        parsed = json.loads(raw_text)
      except json.JSONDecodeError:
        parsed = None
      # region agent log
      agent_log("H5", "arq_prompt_ui.py:call_ollama", "call_success", {"len": len(raw_text), "status": resp.status})
      # endregion
      return {"raw_text": raw_text, "parsed": parsed, "error": None}
  except Exception as exc:
    # region agent log
    agent_log("H5", "arq_prompt_ui.py:call_ollama", "call_error", {"error": str(exc)})
    # endregion
    return {"raw_text": "", "parsed": None, "error": str(exc)}


TEMPLATE = r"""
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>ARQ Prompt UI</title>
  <style>
    body { font-family: Arial, sans-serif; margin: 24px; background: #f7f7f7; }
    h1 { margin-top: 0; }
    .container { display: flex; gap: 16px; }
    .card { background: #fff; padding: 16px; border: 1px solid #ddd; border-radius: 6px; box-shadow: 0 1px 2px rgba(0,0,0,0.05); }
    .card h3 { margin-top: 0; }
    label { display: block; margin-top: 8px; font-weight: 600; }
    textarea, input, select { width: 100%; box-sizing: border-box; padding: 8px; margin-top: 4px; }
    textarea { font-family: Consolas, monospace; min-height: 80px; }
    .row { display: flex; gap: 16px; }
    .row > div { flex: 1; }
    .actions { margin-top: 12px; }
    .btn { background: #0b5cff; color: #fff; border: none; padding: 10px 14px; border-radius: 4px; cursor: pointer; }
    .btn:hover { background: #094bcc; }
    pre { background: #111; color: #eee; padding: 12px; border-radius: 6px; overflow-x: auto; }
    .status { margin-bottom: 12px; color: #0a6c1f; }
    .error { color: #b00020; margin-top: 8px; }
    .small { font-size: 12px; color: #555; }
  </style>
</head>
<body>
  <h1>ARQ Prompt UI</h1>
  {% if status %}<div class="status">{{ status }}</div>{% endif %}
  <div class="card">
    <form method="get" action="{{ url_for('index') }}">
      <label for="prompt_id">Choose prompt</label>
      <select name="prompt_id" id="prompt_id" onchange="this.form.submit()">
        {% for pid in prompt_ids %}
          <option value="{{ pid }}" {% if pid == current_id %}selected{% endif %}>{{ pid }}</option>
        {% endfor %}
      </select>
    </form>
  </div>

  <div class="container">
    <div class="card" style="flex:1;">
      <h3>Edit Prompt</h3>
      <form method="post" action="{{ url_for('index', prompt_id=current_id) }}">
        <label for="preamble">Preamble</label>
        <textarea id="preamble" name="preamble">{{ prompt.preamble }}</textarea>

        <label for="task">Task</label>
        <textarea id="task" name="task">{{ prompt.task }}</textarea>

        <label for="expected_keys">Expected keys (comma or newline separated)</label>
        <textarea id="expected_keys" name="expected_keys">{{ expected_keys_text }}</textarea>

        <label for="arq">ARQ JSON</label>
        <textarea id="arq" name="arq" style="min-height: 180px;">{{ arq_text }}</textarea>

        <div class="actions">
          <button type="submit" name="action" value="save" class="btn">Save</button>
        </div>
      </form>
    </div>

    <div class="card" style="flex:1;">
      <h3>Rendered Prompt</h3>
      <pre>{{ rendered }}</pre>
      <form method="post" action="{{ url_for('index', prompt_id=current_id) }}">
        <div class="row">
          <div>
            <label for="base_url">Base URL</label>
            <input id="base_url" name="base_url" value="{{ base_url }}" />
            <div class="small">Default: http://localhost:11434</div>
          </div>
          <div>
            <label for="model">Model</label>
            <input id="model" name="model" value="{{ model }}" />
            <div class="small">Default: llama3:8b</div>
          </div>
        </div>
        <div class="actions">
          <button type="submit" name="action" value="run" class="btn">Run via Ollama</button>
        </div>
      </form>
      {% if run_result %}
        <h4>Run Result</h4>
        {% if run_result.error %}
          <div class="error">Error: {{ run_result.error }}</div>
        {% endif %}
        {% if run_result.parsed %}
          <div><strong>Parsed JSON:</strong></div>
          <pre>{{ run_result.parsed | tojson(indent=2) }}</pre>
        {% else %}
          <div class="small">Response was not valid JSON; showing raw text.</div>
          <pre>{{ run_result.raw_text }}</pre>
        {% endif %}
      {% endif %}
    </div>
  </div>
</body>
</html>
"""


@app.route("/", methods=["GET", "POST"])
def index():
  status = ""
  prompts = load_prompts()
  prompt_ids = sorted(prompts.keys())
  run_result = None

  current_id = request.args.get("prompt_id") or (prompt_ids[0] if prompt_ids else "")
  if current_id not in prompts and prompt_ids:
    current_id = prompt_ids[0]

  if request.method == "POST":
    action = request.form.get("action", "save")
    # region agent log
    agent_log("H4", "arq_prompt_ui.py:index", "post_request", {"prompt_id": current_id, "action": action})
    # endregion
    if not current_id:
      return "No prompt selected", 400

    if action == "save":
      preamble = request.form.get("preamble", "")
      task = request.form.get("task", "")
      expected_keys_raw = request.form.get("expected_keys", "")
      arq_text = request.form.get("arq", "")

      expected_keys: List[str] = []
      for part in expected_keys_raw.replace(",", "\n").splitlines():
        k = part.strip()
        if k:
          expected_keys.append(k)

      try:
        arq_obj = json.loads(arq_text)
      except json.JSONDecodeError as exc:
        return f"Invalid ARQ JSON: {exc}", 400

      prompt = prompts[current_id]
      prompt["preamble"] = preamble
      prompt["task"] = task
      prompt["expected_keys"] = expected_keys
      prompt["arq"] = arq_obj

      save_prompts(prompts)
      status = f"Saved prompt '{current_id}'."

    elif action == "run":
      base_url = request.form.get("base_url", DEFAULT_BASE_URL)
      model = request.form.get("model", DEFAULT_MODEL)
      prompt = prompts.get(current_id, {})
      rendered_prompt = render_prompt_text(prompt) if prompt else ""
      run_result = call_ollama(rendered_prompt, base_url, model)
      status = f"Ran prompt '{current_id}' via {base_url} ({model})"
    else:
      status = f"Unknown action '{action}'."
  else:
    # region agent log
    agent_log("H4", "arq_prompt_ui.py:index", "get_request", {"prompt_id": current_id})
    # endregion

  prompt = prompts.get(current_id, {})
  expected_keys_text = "\n".join(prompt.get("expected_keys", []))
  arq_text = json.dumps(prompt.get("arq", {}), indent=2)
  rendered = render_prompt_text(prompt) if prompt else ""

  return render_template_string(
    TEMPLATE,
    prompt_ids=prompt_ids,
    current_id=current_id,
    prompt=prompt,
    expected_keys_text=expected_keys_text,
    arq_text=arq_text,
    rendered=rendered,
    status=status,
    base_url=DEFAULT_BASE_URL,
    model=DEFAULT_MODEL,
    run_result=run_result,
  )


if __name__ == "__main__":
  app.run(host="127.0.0.1", port=5004, debug=False)

