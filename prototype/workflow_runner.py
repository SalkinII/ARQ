"""Workflow Runner - Executes workflows defined in workflow.json"""

import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from .state import State
from .node_executor import NodeExecutor
from .llm_client import LlmClient
from .arq_validator import ArqValidator


class WorkflowRunner:
    """Executes workflows from workflow.json files"""
    
    def __init__(
        self,
        llm_client: Optional[LlmClient] = None,
        arq_validator: Optional[ArqValidator] = None
    ):
        """
        Initialize workflow runner.
        
        Args:
            llm_client: LLM client (creates default if None)
            arq_validator: ARQ validator (creates default if None)
        """
        self.llm_client = llm_client or LlmClient()
        self.arq_validator = arq_validator or ArqValidator()
        self.node_executor = NodeExecutor(self.llm_client, self.arq_validator)
    
    def run(self, workflow_path: Path, initial_state: Optional[Dict[str, Any]] = None) -> State:
        """
        Run workflow from workflow.json file.
        
        Args:
            workflow_path: Path to workflow.json file
            initial_state: Initial state dictionary
            
        Returns:
            Final state after workflow execution
        """
        # Load workflow definition
        workflow = self._load_workflow(workflow_path)
        
        # Build execution graph
        graph = self._build_graph(workflow, workflow_path.parent)
        
        # Initialize state
        state = State(initial_state or {})
        state.set("currentNode", workflow["entryNode"])
        
        # Execute nodes in order
        current_node_id = workflow["entryNode"]
        
        while current_node_id:
            # Get node spec path
            node_info = self._find_node(workflow, current_node_id)
            if node_info is None:
                raise ValueError(f"Node '{current_node_id}' not found in workflow")
            
            node_spec_path = workflow_path.parent / node_info["specPath"]
            if not node_spec_path.exists():
                raise FileNotFoundError(f"Node spec not found: {node_spec_path}")
            
            # Execute node
            state = self.node_executor.execute(node_spec_path, state, current_node_id)
            
            # Find next node
            next_node_id = self._find_next_node(workflow, current_node_id)
            current_node_id = next_node_id
        
        return state
    
    def _load_workflow(self, workflow_path: Path) -> Dict[str, Any]:
        """Load workflow.json file"""
        with open(workflow_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def _build_graph(self, workflow: Dict[str, Any], base_path: Path) -> Dict[str, List[str]]:
        """
        Build execution graph from edges.
        
        Args:
            workflow: Workflow definition
            base_path: Base path for resolving node specs
            
        Returns:
            Graph dictionary mapping node_id to list of next node IDs
        """
        graph = {}
        
        for edge in workflow.get("edges", []):
            from_node = edge["from"]
            to_node = edge["to"]
            
            if from_node not in graph:
                graph[from_node] = []
            graph[from_node].append(to_node)
        
        return graph
    
    def _find_node(self, workflow: Dict[str, Any], node_id: str) -> Optional[Dict[str, Any]]:
        """Find node definition by ID"""
        for node in workflow.get("nodes", []):
            if node["id"] == node_id:
                return node
        return None
    
    def _find_next_node(self, workflow: Dict[str, Any], current_node_id: str) -> Optional[str]:
        """
        Find next node to execute after current node.
        
        Args:
            workflow: Workflow definition
            current_node_id: Current node ID
            
        Returns:
            Next node ID or None if workflow should terminate
        """
        # Build graph if not already built
        graph = self._build_graph(workflow, Path("."))
        
        # Find edges from current node
        next_nodes = graph.get(current_node_id, [])
        
        if not next_nodes:
            return None  # End of workflow
        
        # For now, take first edge (no conditional logic)
        return next_nodes[0]

