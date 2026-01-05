# ARQ Toy Workflow (v1)

**Purpose:** Minimal proof-of-concept demonstrating ARQ integration with workflow execution.

## Nodes

- **start**: Entry marker node
- **classify-item**: ARQ-enhanced node that classifies an item as fruit or not using botanical rules
- **end**: Terminal marker node

## Flow

```
start → classify-item → end
```

## Input

State must contain `item` field with the item name to classify.

## Output

State contains:
- `classification`: "fruit" or "not_fruit"
- `reason`: Explanation for the classification
- `arqTrace`: Audit trail of ARQ queries executed

## Example

**Input:**
```json
{"item": "tomato", "currentNode": "start"}
```

**Output:**
```json
{
  "item": "tomato",
  "classification": "fruit",
  "reason": "Tomato develops from a flower and contains seeds",
  "arqTrace": [
    {
      "node_id": "classify-item",
      "arq_query": {...},
      "timestamp": "2025-01-05T10:30:00Z",
      "outcome": "fruit"
    }
  ],
  "currentNode": "end"
}
```

