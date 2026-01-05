"""Simple Ollama API Client"""

import json
import re
from typing import Dict, Any, Optional
import requests


class LlmClient:
    """Ollama API client for LLM calls"""
    
    def __init__(self, base_url: str = "http://localhost:11434", model: str = "llama3:8b"):
        """
        Initialize LLM client.
        
        Args:
            base_url: Ollama base URL
            model: Model name to use
        """
        self.base_url = base_url.rstrip('/')
        self.model = model
    
    def generate(self, prompt: str, timeout: int = 120) -> Dict[str, Any]:
        """
        Call Ollama /api/generate endpoint.
        
        Args:
            prompt: Prompt text
            timeout: Request timeout in seconds
            
        Returns:
            Dictionary with 'arq_query' and 'result' keys
            
        Raises:
            Exception: If API call fails
        """
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False
        }
        
        try:
            response = requests.post(url, json=payload, timeout=timeout)
            response.raise_for_status()
            
            # Parse streaming response (even though stream=False, response may be NDJSON)
            raw_text = response.text
            
            # Try to parse as JSON first
            try:
                data = json.loads(raw_text)
                response_text = data.get("response", "")
            except json.JSONDecodeError:
                # If not JSON, try to extract from NDJSON format
                response_text = self._extract_from_ndjson(raw_text)
            
            # Parse JSON from response text
            parsed = self._extract_json(response_text)
            
            if parsed is None:
                raise ValueError(f"Could not parse JSON from LLM response: {response_text[:200]}")
            
            return parsed
            
        except requests.RequestException as e:
            raise Exception(f"LLM API call failed: {e}") from e
    
    def chat(self, messages: list, timeout: int = 120) -> Dict[str, Any]:
        """
        Call Ollama /api/chat endpoint.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            timeout: Request timeout in seconds
            
        Returns:
            Dictionary with 'arq_query' and 'result' keys
            
        Raises:
            Exception: If API call fails
        """
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False
        }
        
        try:
            response = requests.post(url, json=payload, timeout=timeout)
            response.raise_for_status()
            
            raw_text = response.text
            
            # Try to parse as JSON first
            try:
                data = json.loads(raw_text)
                message_content = data.get("message", {}).get("content", "")
            except json.JSONDecodeError:
                # Try NDJSON format
                message_content = self._extract_from_ndjson(raw_text)
            
            # Parse JSON from response text
            parsed = self._extract_json(message_content)
            
            if parsed is None:
                raise ValueError(f"Could not parse JSON from LLM response: {message_content[:200]}")
            
            return parsed
            
        except requests.RequestException as e:
            raise Exception(f"LLM API call failed: {e}") from e
    
    def _extract_from_ndjson(self, ndjson_text: str) -> str:
        """Extract response text from NDJSON format"""
        lines = ndjson_text.strip().split('\n')
        responses = []
        
        for line in lines:
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
                if "response" in obj and obj["response"]:
                    responses.append(obj["response"])
                elif "message" in obj and obj.get("message", {}).get("content"):
                    responses.append(obj["message"]["content"])
            except json.JSONDecodeError:
                continue
        
        return "".join(responses)
    
    def _extract_json(self, text: str) -> Optional[Dict[str, Any]]:
        """
        Extract JSON from text, handling code fences and plain JSON.
        
        Args:
            text: Text that may contain JSON
            
        Returns:
            Parsed JSON dictionary or None
        """
        # Try direct JSON parse
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        
        # Try to find JSON in code fence
        json_fence_match = re.search(
            r'```json\s*(.+?)\s*```',
            text,
            re.DOTALL
        )
        if json_fence_match:
            try:
                return json.loads(json_fence_match.group(1))
            except json.JSONDecodeError:
                pass
        
        # Try to find JSON object in braces
        brace_match = re.search(r'\{.*\}', text, re.DOTALL)
        if brace_match:
            try:
                return json.loads(brace_match.group(0))
            except json.JSONDecodeError:
                pass
        
        return None

