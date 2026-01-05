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
            # #region agent log
            with open('d:\\vita2025\\ARQ\\.cursor\\debug.log', 'a', encoding='utf-8') as f:
                import time
                f.write(json.dumps({"sessionId":"debug-session","runId":"post-fix","hypothesisId":"C","location":"llm_client.py:44","message":"Sending request to Ollama","data":{"url":url,"model":self.model,"prompt_length":len(prompt),"prompt_preview":prompt[:300]},"timestamp":int(time.time()*1000)})+"\n")
            # #endregion
            
            response = requests.post(url, json=payload, timeout=timeout)
            response.raise_for_status()
            
            # Parse streaming response (even though stream=False, response may be NDJSON)
            raw_text = response.text
            
            # #region agent log
            with open('d:\\vita2025\\ARQ\\.cursor\\debug.log', 'a', encoding='utf-8') as f:
                import time
                f.write(json.dumps({"sessionId":"debug-session","runId":"post-fix","hypothesisId":"C","location":"llm_client.py:50","message":"Received raw response","data":{"raw_text_length":len(raw_text),"raw_text_preview":raw_text[:500],"is_json":False},"timestamp":int(time.time()*1000)})+"\n")
            # #endregion
            
            # Try to parse as JSON first
            try:
                data = json.loads(raw_text)
                response_text = data.get("response", "")
                # #region agent log
                with open('d:\\vita2025\\ARQ\\.cursor\\debug.log', 'a', encoding='utf-8') as f:
                    import time
                    f.write(json.dumps({"sessionId":"debug-session","runId":"post-fix","hypothesisId":"C","location":"llm_client.py:56","message":"Parsed as single JSON","data":{"response_text_length":len(response_text),"response_text_preview":response_text[:500]},"timestamp":int(time.time()*1000)})+"\n")
                # #endregion
            except json.JSONDecodeError:
                # If not JSON, try to extract from NDJSON format
                response_text = self._extract_from_ndjson(raw_text)
                # #region agent log
                with open('d:\\vita2025\\ARQ\\.cursor\\debug.log', 'a', encoding='utf-8') as f:
                    import time
                    f.write(json.dumps({"sessionId":"debug-session","runId":"post-fix","hypothesisId":"C","location":"llm_client.py:61","message":"Extracted from NDJSON","data":{"response_text_length":len(response_text),"response_text_preview":response_text[:500]},"timestamp":int(time.time()*1000)})+"\n")
                # #endregion
            
            # Parse JSON from response text
            parsed = self._extract_json(response_text)
            
            # #region agent log
            with open('d:\\vita2025\\ARQ\\.cursor\\debug.log', 'a', encoding='utf-8') as f:
                import time
                f.write(json.dumps({"sessionId":"debug-session","runId":"post-fix","hypothesisId":"C","location":"llm_client.py:65","message":"JSON extraction result","data":{"parsed":parsed is not None,"parsed_keys":list(parsed.keys()) if parsed else None},"timestamp":int(time.time()*1000)})+"\n")
            # #endregion
            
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
        More aggressive extraction for models that don't follow format.
        
        Args:
            text: Text that may contain JSON
            
        Returns:
            Parsed JSON dictionary or None
        """
        # Try direct JSON parse
        try:
            return json.loads(text.strip())
        except json.JSONDecodeError:
            pass
        
        # Try to find JSON in code fence (json, jsonc, or no language specified)
        json_fence_match = re.search(
            r'```(?:json|jsonc)?\s*(.+?)\s*```',
            text,
            re.DOTALL | re.IGNORECASE
        )
        if json_fence_match:
            try:
                return json.loads(json_fence_match.group(1).strip())
            except json.JSONDecodeError:
                pass
        
        # Try to find JSON object in braces (more aggressive - find deepest nested)
        # Look for { ... } that might be JSON
        brace_matches = list(re.finditer(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text, re.DOTALL))
        # Try largest match first (most likely to be complete JSON)
        for match in sorted(brace_matches, key=lambda m: len(m.group(0)), reverse=True):
            try:
                parsed = json.loads(match.group(0))
                # Validate it has expected structure
                if isinstance(parsed, dict) and ("arq_query" in parsed or "result" in parsed):
                    return parsed
            except json.JSONDecodeError:
                continue
        
        # Last resort: try to find any JSON-like structure
        # Look for lines that look like JSON key-value pairs
        lines = text.split('\n')
        json_lines = []
        in_json = False
        brace_count = 0
        
        for line in lines:
            stripped = line.strip()
            if '{' in stripped:
                in_json = True
                brace_count += stripped.count('{') - stripped.count('}')
            if in_json:
                json_lines.append(line)
                if '}' in stripped:
                    brace_count += stripped.count('}') - stripped.count('{')
                    if brace_count <= 0:
                        json_text = '\n'.join(json_lines)
                        try:
                            return json.loads(json_text)
                        except json.JSONDecodeError:
                            pass
                        json_lines = []
                        in_json = False
                        brace_count = 0
        
        return None

