"""ARQ Prompt Builder - Constructs ARQ-enhanced prompts"""

import json
from typing import Dict, Any, Optional


class ArqPromptBuilder:
    """Builds ARQ-enhanced prompts from templates and state"""
    
    @staticmethod
    def build_arq_prompt(
        preamble: str,
        arq_template: Dict[str, Any],
        task: str,
        state: Dict[str, Any]
    ) -> str:
        """
        Build ARQ-enhanced prompt by substituting state variables.
        
        Args:
            preamble: Preamble text (e.g., "You are a reasoning bot...")
            arq_template: ARQ JSON template with {variable} placeholders
            task: Task description with {variable} placeholders
            state: Current state dictionary for variable substitution
            
        Returns:
            Formatted prompt string
        """
        # Substitute variables in ARQ template
        arq_json = ArqPromptBuilder._substitute_variables(
            json.dumps(arq_template, indent=2),
            state
        )
        
        # Substitute variables in task
        task_text = ArqPromptBuilder._substitute_variables(task, state)
        
        # Build prompt
        parts = []
        if preamble:
            parts.append(preamble.strip())
            parts.append("")
        
        parts.append("## ARQ Structured Query")
        parts.append("```json")
        parts.append(arq_json)
        parts.append("```")
        parts.append("")
        parts.append("## Task")
        parts.append(task_text)
        
        return "\n".join(parts)
    
    @staticmethod
    def _substitute_variables(text: str, state: Dict[str, Any]) -> str:
        """
        Substitute {variable} placeholders with state values.
        
        Supports nested access: {item.name} -> state["item"]["name"]
        Simple access: {item} -> state["item"]
        
        Args:
            text: Text with {variable} placeholders
            state: State dictionary
            
        Returns:
            Text with substituted values
        """
        import re
        
        def replace_var(match):
            var_path = match.group(1)
            parts = var_path.split('.')
            
            value = state
            for part in parts:
                if isinstance(value, dict):
                    value = value.get(part)
                else:
                    return match.group(0)  # Return original if not found
            
            if value is None:
                return match.group(0)  # Return original if None
            
            return str(value)
        
        # Match {variable} or {variable.path}
        pattern = r'\{([^}]+)\}'
        return re.sub(pattern, replace_var, text)

