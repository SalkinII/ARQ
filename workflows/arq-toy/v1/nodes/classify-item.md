# Node: classify-item

ARQ-enhanced node that classifies an item as fruit or not using botanical rules.

## Prompt Template

```text
{preamble}

## ARQ Structured Query

```json
{arq_json}
```

## Task

{task}
```

## ARQ Template

```json
{
  "current_context": "We received the item name: '{item}'",
  "active_guideline": "Classify as fruit or not (botanical rule)",
  "relevant_constraints": [
    "Fruit develops from a flower and contains seeds"
  ],
  "action_taken_before": false,
  "requires_tool": false,
  "tool_name": null,
  "confidence_threshold": 0.5,
  "next_step": "State fruit_or_not and a short reason",
  "reasoning": "Apply botanical definition"
}
```

## Preamble

You are a reasoning bot. You MUST respond with ONLY valid JSON, no prose, no explanations, no markdown. Just pure JSON.

## Task

Return a JSON object with this exact structure. Do not add any text before or after the JSON:

```json
{
  "arq_query": {
    "current_context": "We received the item name: '{item}'",
    "active_guideline": "Classify as fruit or not (botanical rule)",
    "relevant_constraints": ["Fruit develops from a flower and contains seeds"],
    "action_taken_before": false,
    "requires_tool": false,
    "tool_name": null,
    "confidence_threshold": 0.5,
    "next_step": "State fruit_or_not and a short reason",
    "reasoning": "Apply botanical definition"
  },
  "result": {
    "fruit_or_not": "yes",
    "reason": "Your reasoning here"
  }
}
```

CRITICAL: Replace '{item}' in arq_query.current_context with the actual item name from the context above. Set fruit_or_not to "yes" or "no" based on botanical definition. Respond with ONLY the JSON object, nothing else.

## Input

| Field | Type | Prompt Variable | Description |
|-------|------|-----------------|-------------|
| `item` | String | Yes | Item name to classify |

## Output

| Field | Type | Description |
|-------|------|-------------|
| `classification` | String | "fruit" or "not_fruit" |
| `reason` | String | Explanation for classification |

## Post-Processing

```python
if result["fruit_or_not"] == "yes":
    state["classification"] = "fruit"
else:
    state["classification"] = "not_fruit"
state["reason"] = result["reason"]
```

