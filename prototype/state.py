"""State Management for Workflow Execution"""

from typing import Dict, Any, List, Optional
from .arq_trace import ArqTraceEntry


class State:
    """Workflow state with ARQ trace support"""
    
    def __init__(self, initial_data: Optional[Dict[str, Any]] = None):
        """
        Initialize state.
        
        Args:
            initial_data: Initial state data dictionary
        """
        self._data = initial_data.copy() if initial_data else {}
        
        # Ensure arqTrace exists
        if "arqTrace" not in self._data:
            self._data["arqTrace"] = []
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get state value"""
        return self._data.get(key, default)
    
    def set(self, key: str, value: Any) -> None:
        """Set state value"""
        self._data[key] = value
    
    def update(self, updates: Dict[str, Any]) -> None:
        """Update multiple state values"""
        self._data.update(updates)
    
    def add_arq_trace(self, entry: ArqTraceEntry) -> None:
        """Add ARQ trace entry"""
        if "arqTrace" not in self._data:
            self._data["arqTrace"] = []
        self._data["arqTrace"].append(entry.to_dict())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert state to dictionary"""
        return self._data.copy()
    
    def __getitem__(self, key: str) -> Any:
        """Dictionary-style access"""
        return self._data[key]
    
    def __setitem__(self, key: str, value: Any) -> None:
        """Dictionary-style assignment"""
        self._data[key] = value
    
    def __contains__(self, key: str) -> bool:
        """Check if key exists"""
        return key in self._data
    
    def __repr__(self) -> str:
        return f"State({self._data})"

