"""
Lightweight ARQ prompt editor/renderer.

- Lists prompts from arq-toy-prompts.json
- Shows or renders a prompt as the final text sent to the model
- Allows editing a prompt (opens $EDITOR or notepad)

Usage examples:
  python scripts/arq_prompt_editor.py --list
  python scripts/arq_prompt_editor.py --show fruit_check
  python scripts/arq_prompt_editor.py --render pet_choice
  python scripts/arq_prompt_editor.py --edit safety_refusal
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List


REPO_ROOT = Path(__file__).resolve().parent.parent
PROMPTS_PATH = REPO_ROOT / "arq-toy-prompts.json"


def load_prompts() -> Dict[str, Any]:
    if not PROMPTS_PATH.exists():
        raise SystemExit(f"Prompts file not found: {PROMPTS_PATH}")
    with PROMPTS_PATH.open("r", encoding="utf-8") as f:
        data = json.load(f)
    prompts = {}
    for p in data.get("prompts", []):
        prompts[p["id"]] = p
    return prompts


def save_prompts(prompts: Dict[str, Any]) -> None:
    payload = {"prompts": list(prompts.values())}
    with PROMPTS_PATH.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
        f.write("\n")


def render_prompt(p: Dict[str, Any]) -> str:
    arq_json = json.dumps(p["arq"], indent=2)
    parts: List[str] = []
    parts.append(p.get("preamble", "").strip())
    parts.append("")
    parts.append("## ARQ Structured Query")
    parts.append("```json")
    parts.append(arq_json)
    parts.append("```")
    parts.append("")
    parts.append("## Task")
    parts.append(p["task"].strip())
    return "\n".join(parts).strip() + "\n"


def choose_editor() -> List[str]:
    editor = os.environ.get("EDITOR")
    if editor:
        return editor.split()
    return ["notepad"]  # Windows-friendly default


def edit_prompt(prompts: Dict[str, Any], prompt_id: str) -> None:
    if prompt_id not in prompts:
        raise SystemExit(f"Prompt not found: {prompt_id}")
    prompt = prompts[prompt_id]

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".json", mode="w", encoding="utf-8")
    try:
        json.dump(prompt, tmp, indent=2)
        tmp.write("\n")
        tmp.close()

        cmd = choose_editor() + [tmp.name]
        subprocess.run(cmd, check=False)

        with open(tmp.name, "r", encoding="utf-8") as f:
            updated = json.load(f)

        # basic validation
        required = ["id", "mode", "description", "expected_keys", "task", "arq"]
        missing = [k for k in required if k not in updated]
        if missing:
            raise SystemExit(f"Updated prompt missing required keys: {', '.join(missing)}")

        prompts[prompt_id] = updated
        save_prompts(prompts)
        print(f"Saved prompt '{prompt_id}' to {PROMPTS_PATH}")
    finally:
        try:
          os.remove(tmp.name)
        except OSError:
          pass


def main() -> None:
    parser = argparse.ArgumentParser(description="ARQ prompt editor/renderer")
    parser.add_argument("--list", action="store_true", help="List available prompts")
    parser.add_argument("--show", metavar="ID", help="Show raw prompt JSON for ID")
    parser.add_argument("--render", metavar="ID", help="Render full prompt text for ID")
    parser.add_argument("--edit", metavar="ID", help="Edit prompt JSON for ID")
    args = parser.parse_args()

    prompts = load_prompts()

    if args.list or (not args.show and not args.render and not args.edit):
        print("Available prompts:")
        for pid, p in prompts.items():
            print(f"- {pid} ({p['mode']}): {p.get('description','')}")
        return

    if args.show:
        pid = args.show
        if pid not in prompts:
            raise SystemExit(f"Prompt not found: {pid}")
        print(json.dumps(prompts[pid], indent=2))
        return

    if args.render:
        pid = args.render
        if pid not in prompts:
            raise SystemExit(f"Prompt not found: {pid}")
        print(render_prompt(prompts[pid]))
        return

    if args.edit:
        edit_prompt(prompts, args.edit)
        return


if __name__ == "__main__":
    main()

