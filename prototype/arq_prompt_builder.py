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
        # Substitute variables in ARQ template DICT first, then convert to JSON
        # This ensures {variable} placeholders in string values are replaced
        substituted_template = ArqPromptBuilder._substitute_variables_in_dict(arq_template, state)
        arq_json = json.dumps(substituted_template, indent=2)
        
        # Substitute variables in task
        task_text = ArqPromptBuilder._substitute_variables(task, state)
        
        # Build prompt
        parts = []
        
        # Add explicit JSON-only instruction first
        parts.append("IMPORTANT: You must respond with ONLY valid JSON. No prose, no explanations, no markdown formatting. Just pure JSON starting with { and ending with }.")
        parts.append("")
        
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
        parts.append("")
        parts.append("Remember: Respond with ONLY JSON, nothing else.")
        
        final_prompt = "\n".join(parts)
        
        # #region agent log
        with open('d:\\vita2025\\ARQ\\.cursor\\debug.log', 'a', encoding='utf-8') as f:
            import time
            f.write(json.dumps({"sessionId":"debug-session","runId":"post-fix","hypothesisId":"E","location":"arq_prompt_builder.py:52","message":"Built prompt","data":{"state_keys":list(state.keys()),"arq_template_has_item":str(arq_template).find("{item}")>=0,"arq_json_has_item":arq_json.find("{item}")>=0,"task_has_item":task.find("{item}")>=0,"task_text_has_item":task_text.find("{item}")>=0,"task_length":len(task_text),"task_preview":task_text[:300],"prompt_length":len(final_prompt),"prompt_preview":final_prompt[:500],"full_prompt":final_prompt},"timestamp":int(time.time()*1000)})+"\n")
        # #endregion
        
        return final_prompt
    
    @staticmethod
    def _substitute_variables_in_dict(obj: Any, state: Dict[str, Any]) -> Any:
        """
        Recursively substitute {variable} placeholders in a dict/list structure.
        
        Args:
            obj: Dictionary, list, or string to process
            state: State dictionary
            
        Returns:
            Object with substituted values
        """
        if isinstance(obj, dict):
            return {k: ArqPromptBuilder._substitute_variables_in_dict(v, state) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [ArqPromptBuilder._substitute_variables_in_dict(item, state) for item in obj]
        elif isinstance(obj, str):
            return ArqPromptBuilder._substitute_variables(obj, state)
        else:
            return obj
    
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

