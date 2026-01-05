"""Main entry point for running ARQ toy workflow"""

import json
import sys
from pathlib import Path

# Handle both script and module execution
try:
    from .workflow_runner import WorkflowRunner
    from .llm_client import LlmClient
    from .arq_validator import ArqValidator
except ImportError:
    # If running as script, add parent directory to path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from prototype.workflow_runner import WorkflowRunner
    from prototype.llm_client import LlmClient
    from prototype.arq_validator import ArqValidator


def main():
    """Run ARQ toy workflow"""
    
    # Configuration
    # Resolve path relative to project root (two levels up from prototype/)
    project_root = Path(__file__).parent.parent
    workflow_path = project_root / "workflows" / "arq-toy" / "v1" / "workflow.json"
    ollama_url = "http://localhost:11434"
    model = "llama3:8b"
    
    # Parse command line args
    if len(sys.argv) > 1:
        item = sys.argv[1]
    else:
        item = "tomato"  # Default
    
    print(f"Running ARQ toy workflow with item: {item}")
    print(f"Workflow: {workflow_path}")
    print(f"Ollama: {ollama_url} ({model})")
    print("-" * 60)
    
    # Initialize components
    llm_client = LlmClient(base_url=ollama_url, model=model)
    arq_validator = ArqValidator()
    runner = WorkflowRunner(llm_client=llm_client, arq_validator=arq_validator)
    
    # Initial state
    initial_state = {
        "item": item,
        "currentNode": "start"
    }
    
    try:
        # Run workflow
        final_state = runner.run(workflow_path, initial_state)
        
        # Print results
        print("\n" + "=" * 60)
        print("WORKFLOW COMPLETED")
        print("=" * 60)
        print(f"\nItem: {final_state.get('item')}")
        print(f"Classification: {final_state.get('classification', 'N/A')}")
        print(f"Reason: {final_state.get('reason', 'N/A')}")
        print(f"\nARQ Trace Entries: {len(final_state.get('arqTrace', []))}")
        
        # Print ARQ trace
        if final_state.get('arqTrace'):
            print("\n" + "-" * 60)
            print("ARQ TRACE")
            print("-" * 60)
            for i, entry in enumerate(final_state.get('arqTrace', []), 1):
                print(f"\n[{i}] Node: {entry['node_id']}")
                print(f"    Timestamp: {entry['timestamp']}")
                print(f"    Outcome: {entry.get('outcome', 'N/A')}")
                print(f"    ARQ Query:")
                print(json.dumps(entry['arq_query'], indent=6))
        
        # Print full state (optional)
        if len(sys.argv) > 2 and sys.argv[2] == "--verbose":
            print("\n" + "-" * 60)
            print("FULL STATE")
            print("-" * 60)
            print(json.dumps(final_state.to_dict(), indent=2))
        
        return 0
        
    except Exception as e:
        print(f"\nERROR: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())

