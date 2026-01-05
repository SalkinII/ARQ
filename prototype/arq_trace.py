"""ARQ Trace Entry Model"""

from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Dict, Any, Optional


@dataclass
class ArqTraceEntry:
    """ARQ audit trail entry"""
    
    node_id: str
    arq_query: Dict[str, Any]
    timestamp: str
    outcome: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return asdict(self)
    
    @classmethod
    def create(
        cls,
        node_id: str,
        arq_query: Dict[str, Any],
        outcome: Optional[str] = None
    ) -> 'ArqTraceEntry':
        """
        Create trace entry with current timestamp.
        
        Args:
            node_id: Node identifier
            arq_query: ARQ query dictionary
            outcome: Optional outcome description
            
        Returns:
            ArqTraceEntry instance
        """
        return cls(
            node_id=node_id,
            arq_query=arq_query,
            timestamp=datetime.utcnow().isoformat() + "Z",
            outcome=outcome
        )

