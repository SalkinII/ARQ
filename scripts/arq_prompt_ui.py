"""
Minimal Flask UI to list, view, render, and edit ARQ toy prompts.

Usage:
  python scripts/arq_prompt_ui.py
Then open http://localhost:5004
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
import urllib.error
from pathlib import Path
from typing import Dict, Any, List, Optional

from flask import Flask, request, redirect, url_for, render_template_string

# Add prototype to path for workflow imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    from prototype.workflow_runner import WorkflowRunner
    from prototype.llm_client import LlmClient
    from prototype.arq_validator import ArqValidator
except ImportError:
    # Graceful degradation if prototype not available
    WorkflowRunner = None
    LlmClient = None
    ArqValidator = None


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


def discover_workflows() -> Dict[str, Dict[str, Any]]:
  """
  Discover workflows by scanning workflows/ directory for workflow.json files.
  
  Returns:
    Dictionary mapping workflow ID to workflow metadata (id, name, version, description, path)
  """
  workflows = {}
  workflows_dir = REPO_ROOT / "workflows"
  
  if not workflows_dir.exists():
    return workflows
  
  # Recursively find all workflow.json files
  for workflow_json_path in workflows_dir.rglob("workflow.json"):
    try:
      with open(workflow_json_path, 'r', encoding='utf-8') as f:
        workflow_data = json.load(f)
      
      workflow_id = workflow_data.get("id")
      if workflow_id:
        workflows[workflow_id] = {
          "id": workflow_id,
          "name": workflow_data.get("name", workflow_id),
          "version": workflow_data.get("version", "unknown"),
          "description": workflow_data.get("description", ""),
          "path": str(workflow_json_path)
        }
    except Exception as exc:
      # Skip invalid workflow files
      agent_log("H6", "arq_prompt_ui.py:discover_workflows", "workflow_load_error", {
        "path": str(workflow_json_path),
        "error": str(exc)
      })
  
  return workflows


def run_workflow(workflow_path: str, initial_state: Dict[str, Any], base_url: str, model: str) -> Dict[str, Any]:
  """
  Execute a workflow and return final state.
  
  Args:
    workflow_path: Path to workflow.json file
    initial_state: Initial state dictionary
    base_url: Ollama base URL
    model: Model name
    
  Returns:
    Dictionary with 'state' (final state dict) and 'error' (error message if any)
  """
  if WorkflowRunner is None:
    return {"state": None, "error": "WorkflowRunner not available. Ensure prototype module is installed."}
  
  try:
    workflow_path_obj = Path(workflow_path)
    if not workflow_path_obj.exists():
      return {"state": None, "error": f"Workflow file not found: {workflow_path}"}
    
    # Initialize components
    llm_client = LlmClient(base_url=base_url, model=model)
    arq_validator = ArqValidator()
    runner = WorkflowRunner(llm_client=llm_client, arq_validator=arq_validator)
    
    # Ensure currentNode is set
    if "currentNode" not in initial_state:
      # Load workflow to get entry node
      with open(workflow_path_obj, 'r', encoding='utf-8') as f:
        workflow_data = json.load(f)
      initial_state["currentNode"] = workflow_data.get("entryNode", "start")
    
    # Run workflow
    final_state = runner.run(workflow_path_obj, initial_state)
    
    return {"state": final_state.to_dict(), "error": None}
    
  except Exception as exc:
    import traceback
    error_msg = f"Workflow execution failed: {str(exc)}"
    agent_log("H7", "arq_prompt_ui.py:run_workflow", "workflow_execution_error", {
      "workflow_path": workflow_path,
      "error": str(exc),
      "traceback": traceback.format_exc()
    })
    return {"state": None, "error": error_msg}


TEMPLATE = r"""
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>ARQ Prompt UI</title>
  <style>
    body { font-family: Arial, sans-serif; margin: 24px; background: #f7f7f7; }
    h1 { margin-top: 0; }
    h2 { margin-top: 24px; margin-bottom: 12px; border-bottom: 2px solid #ddd; padding-bottom: 8px; }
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
    .trace-entry { margin-top: 16px; padding: 12px; background: #f9f9f9; border-left: 3px solid #0b5cff; }
    .trace-entry h4 { margin-top: 0; }
  </style>
</head>
<body>
  <h1>ARQ Prompt UI</h1>
  {% if status %}<div class="status">{{ status }}</div>{% endif %}
  
  <h2>Prompts</h2>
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

  <h2>Workflows</h2>
  <div class="card">
    <form method="get" action="{{ url_for('index') }}">
      <label for="workflow_id">Choose workflow</label>
      <select name="workflow_id" id="workflow_id" onchange="this.form.submit()">
        <option value="">-- Select workflow --</option>
        {% for wid, wf in workflows.items() %}
          <option value="{{ wid }}" {% if wid == current_workflow_id %}selected{% endif %}>
            {{ wf.name }} ({{ wf.version }})
          </option>
        {% endfor %}
      </select>
    </form>
  </div>

  {% if current_workflow %}
    <div class="container">
      <div class="card" style="flex:1;">
        <h3>Workflow: {{ current_workflow.name }}</h3>
        <p class="small">{{ current_workflow.description }}</p>
        <form method="post" action="{{ url_for('index', workflow_id=current_workflow_id) }}">
          <label for="workflow_item">Item to classify</label>
          <input id="workflow_item" name="workflow_item" value="{{ workflow_item }}" placeholder="e.g., tomato" />
          <div class="small">Enter the item name to classify (for arq-toy workflow)</div>
          
          <div class="row" style="margin-top: 12px;">
            <div>
              <label for="workflow_base_url">Base URL</label>
              <input id="workflow_base_url" name="workflow_base_url" value="{{ base_url }}" />
            </div>
            <div>
              <label for="workflow_model">Model</label>
              <input id="workflow_model" name="workflow_model" value="{{ model }}" />
            </div>
          </div>
          
          <div class="actions">
            <button type="submit" name="action" value="run_workflow" class="btn">Run Workflow</button>
          </div>
        </form>
      </div>

      <div class="card" style="flex:1;">
        <h3>Workflow Results</h3>
        {% if workflow_result %}
          {% if workflow_result.error %}
            <div class="error">Error: {{ workflow_result.error }}</div>
          {% else %}
            {% set state = workflow_result.state %}
            <h4>Final State</h4>
            <div><strong>Item:</strong> {{ state.get('item', 'N/A') }}</div>
            <div><strong>Classification:</strong> {{ state.get('classification', 'N/A') }}</div>
            <div><strong>Reason:</strong> {{ state.get('reason', 'N/A') }}</div>
            <div><strong>Current Node:</strong> {{ state.get('currentNode', 'N/A') }}</div>
            
            {% set trace = state.get('arqTrace', []) %}
            {% if trace %}
              <h4 style="margin-top: 24px;">ARQ Trace ({{ trace|length }} entries)</h4>
              {% for entry in trace %}
                <div class="trace-entry">
                  <h4>[{{ loop.index }}] Node: {{ entry.node_id }}</h4>
                  <div class="small">Timestamp: {{ entry.timestamp }}</div>
                  {% if entry.outcome %}
                    <div class="small">Outcome: {{ entry.outcome }}</div>
                  {% endif %}
                  <div><strong>ARQ Query:</strong></div>
                  <pre>{{ entry.arq_query | tojson(indent=2) }}</pre>
                </div>
              {% endfor %}
            {% else %}
              <div class="small">No ARQ trace entries.</div>
            {% endif %}
            
            <details style="margin-top: 16px;">
              <summary class="small" style="cursor: pointer;">View Full State JSON</summary>
              <pre style="margin-top: 8px;">{{ state | tojson(indent=2) }}</pre>
            </details>
          {% endif %}
        {% else %}
          <div class="small">No workflow executed yet. Select a workflow and click "Run Workflow".</div>
        {% endif %}
      </div>
    </div>
  {% endif %}
</body>
</html>
"""


@app.route("/", methods=["GET", "POST"])
def index():
  status = ""
  prompts = load_prompts()
  prompt_ids = sorted(prompts.keys())
  run_result = None
  
  # Discover workflows
  workflows = discover_workflows()
  workflow_ids = sorted(workflows.keys())
  
  # Get current selections
  current_id = request.args.get("prompt_id") or (prompt_ids[0] if prompt_ids else "")
  if current_id not in prompts and prompt_ids:
    current_id = prompt_ids[0]
  
  current_workflow_id = request.args.get("workflow_id") or ""
  current_workflow = workflows.get(current_workflow_id) if current_workflow_id else None
  workflow_result = None
  workflow_item = request.form.get("workflow_item", "") or request.args.get("workflow_item", "")

  if request.method == "POST":
    action = request.form.get("action", "save")
    # region agent log
    agent_log("H4", "arq_prompt_ui.py:index", "post_request", {
      "prompt_id": current_id,
      "workflow_id": current_workflow_id,
      "action": action
    })
    # endregion
    
    if action == "run_workflow":
      # Handle workflow execution
      if not current_workflow_id:
        status = "No workflow selected."
      else:
        base_url = request.form.get("workflow_base_url", DEFAULT_BASE_URL)
        model = request.form.get("workflow_model", DEFAULT_MODEL)
        workflow_item = request.form.get("workflow_item", "")
        
        # Build initial state
        initial_state = {}
        if workflow_item:
          initial_state["item"] = workflow_item
        
        # Execute workflow
        workflow_result = run_workflow(
          current_workflow["path"],
          initial_state,
          base_url,
          model
        )
        
        if workflow_result.get("error"):
          status = f"Workflow execution failed: {workflow_result['error']}"
        else:
          status = f"Workflow '{current_workflow['name']}' executed successfully."
    
    elif action == "save":
      if not current_id:
        return "No prompt selected", 400
      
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
      if not current_id:
        return "No prompt selected", 400
      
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
    agent_log("H4", "arq_prompt_ui.py:index", "get_request", {
      "prompt_id": current_id,
      "workflow_id": current_workflow_id
    })
    # endregion

  prompt = prompts.get(current_id, {}) if current_id else {}
  expected_keys_text = "\n".join(prompt.get("expected_keys", [])) if prompt else ""
  arq_text = json.dumps(prompt.get("arq", {}), indent=2) if prompt else ""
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
    workflows=workflows,
    workflow_ids=workflow_ids,
    current_workflow_id=current_workflow_id,
    current_workflow=current_workflow,
    workflow_result=workflow_result,
    workflow_item=workflow_item,
  )


if __name__ == "__main__":
  app.run(host="127.0.0.1", port=5004, debug=False)

