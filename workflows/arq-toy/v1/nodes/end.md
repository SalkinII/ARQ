# Node: End

Terminal marker for ARQ toy workflow.

## Prompt Template

No prompt needed - this is a control node.

## Input

| Field | Type | Description |
|-------|------|-------------|
| `currentNode` | String | Previous node ID |

## Output

| Field | Type | Description |
|-------|------|-------------|
| `currentNode` | String | Set to "end" |

## Post-Processing

No processing - workflow terminates here.

