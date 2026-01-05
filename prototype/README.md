# ARQ Workflow Integration Prototype

Minimal Python prototype demonstrating ARQ (Augmented Reasoning Query) integration with declarative workflow execution.

## Overview

This prototype shows how ARQ-structured reasoning can be integrated into workflow nodes, providing:
- Structured LLM reasoning before task execution
- JSON Schema validation of ARQ queries
- Complete audit trail via ARQ trace logging
- Declarative workflow definitions (JSON + Markdown)

## Structure

```
prototype/
├── arq_schema.json          # ARQ query JSON Schema
├── arq_validator.py         # ARQ query validator
├── arq_prompt_builder.py    # ARQ prompt construction
├── arq_trace.py            # ARQ trace entry model
├── state.py                # State management
├── llm_client.py           # Ollama API client
├── node_executor.py        # Single node execution
├── workflow_runner.py      # Workflow execution engine
├── run_toy_workflow.py     # Main entry point
└── requirements.txt        # Python dependencies

workflows/arq-toy/v1/
├── workflow.json           # Workflow DAG definition
├── state-schema.json       # State JSON Schema
├── workflow.md            # Documentation
└── nodes/
    ├── start.md
    ├── classify-item.md   # ARQ-enhanced node
    └── end.md
```

## Installation

```bash
pip install -r prototype/requirements.txt
```

## Usage

### Prerequisites

- Ollama running locally at `http://localhost:11434`
- Model `llama3:8b` available (or modify `run_toy_workflow.py`)

### Run Workflow

```bash
# Run with default item (tomato)
python -m prototype.run_toy_workflow

# Run with custom item
python -m prototype.run_toy_workflow apple

# Run with verbose output
python -m prototype.run_toy_workflow apple --verbose
```

### Example Output

```
Running ARQ toy workflow with item: tomato
Workflow: workflows/arq-toy/v1/workflow.json
Ollama: http://localhost:11434 (llama3:8b)
------------------------------------------------------------

============================================================
WORKFLOW COMPLETED
============================================================

Item: tomato
Classification: fruit
Reason: Tomato develops from a flower and contains seeds

ARQ Trace Entries: 1

------------------------------------------------------------
ARQ TRACE
------------------------------------------------------------

[1] Node: classify-item
    Timestamp: 2025-01-05T10:30:00Z
    Outcome: fruit
    ARQ Query:
      {
        "current_context": "We received the item name: 'tomato'",
        "active_guideline": "Classify as fruit or not (botanical rule)",
        ...
      }
```

## How It Works

1. **Workflow Loading**: Reads `workflow.json` to get DAG structure
2. **Node Execution**: For each node:
   - Parses markdown spec file
   - Builds ARQ-enhanced prompt (preamble + ARQ JSON + task)
   - Calls LLM via Ollama API
   - Parses response JSON
   - Validates ARQ query against schema
   - Updates state with result
   - Logs ARQ trace entry
3. **State Passing**: State flows between nodes via edges
4. **Completion**: Returns final state with full ARQ trace

## ARQ Integration Pattern

Each ARQ-enhanced node follows this pattern:

1. **Build Prompt**: Merge ARQ template with state variables
2. **Call LLM**: Send prompt, receive structured JSON response
3. **Validate**: Check ARQ query against JSON Schema
4. **Update State**: Store result and add trace entry

## Extending

### Add New Node

1. Create markdown file in `workflows/arq-toy/v1/nodes/`
2. Define ARQ template, preamble, and task
3. Add node to `workflow.json`
4. Add edge to connect nodes

### Custom LLM Client

Replace `LlmClient` with your own implementation that returns:
```python
{
    "arq_query": {...},  # Validated ARQ query
    "result": {...}      # Task result
}
```

## Limitations

- Sequential execution only (no conditional edges)
- No error handling/retries
- Simple state management (dict-based)
- No parallel node execution
- Requires Ollama running locally

## Next Steps

- Port to Java/LangGraph4j
- Add conditional edges
- Implement error handling
- Support parallel execution
- Add workflow versioning

