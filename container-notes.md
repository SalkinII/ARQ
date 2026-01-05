# Python container usage (general_prototyping_repo-python-compute-1)

- Running container ID: `f5835444892ec0ada26dac6dd81d5a4cf605c3b75dce4bfe34bbb041fc6a5030`
- Image: `general_prototyping_repo-python-compute`
- Ports exposed on host: `8000`, `5001` (already used by the app inside the container)

## Repo location inside container
- Repo copied to: `/workspace/arq`
- Prompts file: `/workspace/arq/arq-toy-prompts.json`
- Debug log path used by instrumentation: `/workspace/arq/.cursor/debug.log` (copy back to host when needed)

## Quick commands
- Shell: `docker exec -it f5835444892ec0ada26dac6dd81d5a4cf605c3b75dce4bfe34bbb041fc6a5030 /bin/sh`
- Run PS runner: `docker exec -w /workspace/arq f5835444892ec0ada26dac6dd81d5a4cf605c3b75dce4bfe34bbb041fc6a5030 python scripts/run-arq-toy.ps1` (use pwsh inside container if available; otherwise run via PowerShell on host)
- Render/load prompts via Python: `docker exec -w /workspace/arq f5835444892ec0ada26dac6dd81d5a4cf605c3b75dce4bfe34bbb041fc6a5030 python -c "from scripts import arq_prompt_ui as ui; p=ui.load_prompts(); print(len(p))"`

## Flask UI
- Flask already installed in the container (`pip show Flask` -> 3.1.2).
- To run UI inside container for local testing: `docker exec -w /workspace/arq f5835444892ec0ada26dac6dd81d5a4cf605c3b75dce4bfe34bbb041fc6a5030 python scripts/arq_prompt_ui.py --host 0.0.0.0 --port 5002`
- To reach the UI from host, either (a) use `docker exec` with `curl` inside the container, or (b) restart/run a container with `-p 5002:5002` mapping if you want host access.

## Copy logs back to host
- Copy instrumentation logs to host path: `docker cp f5835444892ec0ada26dac6dd81d5a4cf605c3b75dce4bfe34bbb041fc6a5030:/workspace/arq/.cursor/debug.log D:\\vita2025\\ARQ\\.cursor\\debug.log`


