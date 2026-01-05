"""Node Executor - Executes a single workflow node with ARQ integration"""

import json
import re
from pathlib import Path
from typing import Dict, Any, Optional
from .state import State
from .arq_prompt_builder import ArqPromptBuilder
from .arq_validator import ArqValidator, ArqValidationException
from .arq_trace import ArqTraceEntry
from .llm_client import LlmClient


class NodeExecutor:
    """Executes a workflow node with ARQ integration"""
    
    def __init__(self, llm_client: LlmClient, arq_validator: ArqValidator):
        """
        Initialize node executor.
        
        Args:
            llm_client: LLM client for API calls
            arq_validator: ARQ query validator
        """
        self.llm_client = llm_client
        self.arq_validator = arq_validator
    
    def execute(self, node_spec_path: Path, state: State, node_id: str) -> State:
        """
        Execute a node from its spec file.
        
        Args:
            node_spec_path: Path to node markdown spec file
            state: Current workflow state
            node_id: Node identifier
            
        Returns:
            Updated state
            
        Raises:
            Exception: If node execution fails
        """
        # Parse node spec
        spec = self._parse_node_spec(node_spec_path)
        
        # Check if this is a control node (no LLM call)
        if spec.get("is_control_node", False):
            state.set("currentNode", node_id)
            return state
        
        # Build ARQ prompt
        prompt = self._build_prompt(spec, state)
        
        # #region agent log
        import time
        with open('d:\\vita2025\\ARQ\\.cursor\\debug.log', 'a', encoding='utf-8') as f:
            f.write(json.dumps({"sessionId":"debug-session","runId":"post-fix","hypothesisId":"B","location":"node_executor.py:52","message":"Built prompt for node","data":{"node_id":node_id,"state_dict":state.to_dict(),"prompt_length":len(prompt),"prompt_preview":prompt[:400]},"timestamp":int(time.time()*1000)})+"\n")
        # #endregion
        
        # Call LLM - try chat API first (better format following), fallback to generate
        try:
            # Use chat API for better JSON format adherence
            messages = [
                {"role": "user", "content": prompt}
            ]
            response = self.llm_client.chat(messages)
            
            # #region agent log
            import time
            with open('d:\\vita2025\\ARQ\\.cursor\\debug.log', 'a', encoding='utf-8') as f:
                f.write(json.dumps({"sessionId":"debug-session","runId":"post-fix","hypothesisId":"D","location":"node_executor.py:59","message":"Received LLM response","data":{"response_keys":list(response.keys()) if isinstance(response,dict) else None,"has_arq_query":"arq_query" in response if isinstance(response,dict) else False,"has_result":"result" in response if isinstance(response,dict) else False},"timestamp":int(time.time()*1000)})+"\n")
            # #endregion
        except Exception as e:
            raise Exception(f"LLM call failed for node {node_id}: {e}") from e
        
        # Extract ARQ query and result
        arq_query = response.get("arq_query")
        result = response.get("result")
        
        # #region agent log
        import time
        with open('d:\\vita2025\\ARQ\\.cursor\\debug.log', 'a', encoding='utf-8') as f:
            f.write(json.dumps({"sessionId":"debug-session","runId":"post-fix","hypothesisId":"G","location":"node_executor.py:77","message":"Extracted arq_query and result","data":{"arq_query_keys":list(arq_query.keys()) if arq_query else None,"result_keys":list(result.keys()) if result else None},"timestamp":int(time.time()*1000)})+"\n")
        # #endregion
        
        if arq_query is None:
            raise ValueError(f"Response missing 'arq_query' field: {response}")
        if result is None:
            raise ValueError(f"Response missing 'result' field: {response}")
        
        # Validate ARQ query
        try:
            self.arq_validator.validate(arq_query)
            # #region agent log
            import time
            with open('d:\\vita2025\\ARQ\\.cursor\\debug.log', 'a', encoding='utf-8') as f:
                f.write(json.dumps({"sessionId":"debug-session","runId":"post-fix","hypothesisId":"G","location":"node_executor.py:87","message":"ARQ validation passed","data":{},"timestamp":int(time.time()*1000)})+"\n")
            # #endregion
        except ArqValidationException as e:
            # #region agent log
            import time
            with open('d:\\vita2025\\ARQ\\.cursor\\debug.log', 'a', encoding='utf-8') as f:
                f.write(json.dumps({"sessionId":"debug-session","runId":"post-fix","hypothesisId":"G","location":"node_executor.py:89","message":"ARQ validation failed","data":{"error":str(e)},"timestamp":int(time.time()*1000)})+"\n")
            # #endregion
            raise Exception(f"ARQ validation failed for node {node_id}: {e}") from e
        
        # Update state with result
        self._apply_result(spec, state, result)
        
        # Add ARQ trace entry
        outcome = self._extract_outcome(spec, result)
        trace_entry = ArqTraceEntry.create(
            node_id=node_id,
            arq_query=arq_query,
            outcome=outcome
        )
        state.add_arq_trace(trace_entry)
        
        # Update currentNode
        state.set("currentNode", node_id)
        
        return state
    
    def _parse_node_spec(self, spec_path: Path) -> Dict[str, Any]:
        """
        Parse node markdown spec file.
        
        Args:
            spec_path: Path to markdown file
            
        Returns:
            Parsed spec dictionary
        """
        content = spec_path.read_text(encoding='utf-8')
        
        spec = {
            "is_control_node": False,
            "preamble": "",
            "arq_template": None,
            "task": "",
            "post_processing": None
        }
        
        # Check if control node (start/end)
        if "Entry marker" in content or "Terminal marker" in content:
            spec["is_control_node"] = True
            return spec
        
        # Extract ARQ template (JSON code block)
        arq_match = re.search(
            r'## ARQ Template\s*```json\s*(.+?)\s*```',
            content,
            re.DOTALL
        )
        if arq_match:
            try:
                spec["arq_template"] = json.loads(arq_match.group(1))
            except json.JSONDecodeError:
                pass
        
        # Extract preamble
        preamble_match = re.search(
            r'## Preamble\s*\n(.+?)(?=\n##|\Z)',
            content,
            re.DOTALL
        )
        if preamble_match:
            spec["preamble"] = preamble_match.group(1).strip()
        
        # Extract task - need to skip the "Prompt Template" section which also has "## Task"
        # Find the last occurrence of "## Task" (the actual task section, not the template placeholder)
        # Match until next ## header or end of file
        task_matches = list(re.finditer(
            r'## Task\s*\n(.*?)(?=\n## [A-Z]|\Z)',
            content,
            re.DOTALL
        ))
        if task_matches:
            # Use the last match (actual Task section, not Prompt Template placeholder)
            task_match = task_matches[-1]
            spec["task"] = task_match.group(1).strip()
            # #region agent log
            import time
            with open('d:\\vita2025\\ARQ\\.cursor\\debug.log', 'a', encoding='utf-8') as f:
                f.write(json.dumps({"sessionId":"debug-session","runId":"post-fix","hypothesisId":"F","location":"node_executor.py:156","message":"Extracted task text","data":{"task_length":len(spec["task"]),"task_preview":spec["task"][:400],"task_full":spec["task"]},"timestamp":int(time.time()*1000)})+"\n")
            # #endregion
        
        # Extract post-processing (if present)
        postproc_match = re.search(
            r'## Post-Processing\s*```python\s*(.+?)\s*```',
            content,
            re.DOTALL
        )
        if postproc_match:
            spec["post_processing"] = postproc_match.group(1).strip()
        
        return spec
    
    def _build_prompt(self, spec: Dict[str, Any], state: State) -> str:
        """
        Build ARQ-enhanced prompt from spec and state.
        
        Args:
            spec: Parsed node spec
            state: Current state
            
        Returns:
            Formatted prompt string
        """
        if spec["arq_template"] is None:
            raise ValueError("Node spec missing ARQ template")
        
        return ArqPromptBuilder.build_arq_prompt(
            preamble=spec["preamble"],
            arq_template=spec["arq_template"],
            task=spec["task"],
            state=state.to_dict()
        )
    
    def _apply_result(self, spec: Dict[str, Any], state: State, result: Dict[str, Any]) -> None:
        """
        Apply node result to state.
        
        Args:
            spec: Node spec
            state: State to update
            result: Result dictionary from LLM
        """
        # Simple mapping: if result has fruit_or_not, map to classification
        if "fruit_or_not" in result:
            if result["fruit_or_not"] == "yes":
                state.set("classification", "fruit")
            else:
                state.set("classification", "not_fruit")
        
        # Copy reason if present
        if "reason" in result:
            state.set("reason", result["reason"])
        
        # Copy all other result fields
        for key, value in result.items():
            if key not in ["fruit_or_not"]:  # Already handled
                state.set(key, value)
    
    def _extract_outcome(self, spec: Dict[str, Any], result: Dict[str, Any]) -> Optional[str]:
        """
        Extract outcome string from result for trace logging.
        
        Args:
            spec: Node spec
            result: Result dictionary
            
        Returns:
            Outcome string or None
        """
        if "classification" in result:
            return result["classification"]
        if "fruit_or_not" in result:
            return result["fruit_or_not"]
        return None

