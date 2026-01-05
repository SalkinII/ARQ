"""ARQ Query JSON Schema Validator"""

import json
from pathlib import Path
from typing import Dict, Any
import jsonschema
from jsonschema import validate, ValidationError


class ArqValidationException(Exception):
    """Raised when ARQ query validation fails"""
    pass


class ArqValidator:
    """Validates ARQ queries against JSON Schema"""
    
    def __init__(self, schema_path: Path = None):
        """
        Initialize validator with ARQ schema.
        
        Args:
            schema_path: Path to arq_schema.json. If None, uses default location.
        """
        if schema_path is None:
            schema_path = Path(__file__).parent / "arq_schema.json"
        
        with open(schema_path, 'r', encoding='utf-8') as f:
            self.schema = json.load(f)
    
    def validate(self, arq_query: Dict[str, Any]) -> None:
        """
        Validate ARQ query against schema.
        
        Args:
            arq_query: ARQ query dictionary to validate
            
        Raises:
            ArqValidationException: If validation fails
        """
        try:
            validate(instance=arq_query, schema=self.schema)
        except ValidationError as e:
            raise ArqValidationException(
                f"ARQ query validation failed: {e.message}"
            ) from e
    
    def is_valid(self, arq_query: Dict[str, Any]) -> bool:
        """
        Check if ARQ query is valid without raising exception.
        
        Args:
            arq_query: ARQ query dictionary to validate
            
        Returns:
            True if valid, False otherwise
        """
        try:
            self.validate(arq_query)
            return True
        except ArqValidationException:
            return False

