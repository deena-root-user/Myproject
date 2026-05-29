"""
PAXIS Agent — Ollama Client
Communicates with Ollama REST API to call the Plutus LLM.
Supports vision (image) + text prompts with timeout handling.
"""
from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional

import httpx
from loguru import logger

from agent.config import settings


class OllamaClient:
    """Async-ready Ollama REST API client."""

    def __init__(self):
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.ollama_model
        self.timeout = settings.inference_timeout_seconds

    def chat(
        self,
        messages: List[Dict[str, Any]],
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
    ) -> Optional[str]:
        """
        Send a chat request to Ollama. Returns the raw text response string.
        Returns None on timeout or error → caller should force HOLD.

        Args:
            messages: List of {"role": "system"|"user"|"assistant", "content": str|list}
                      For vision: content can be a list with image data
            temperature: Override settings temperature
            top_p: Override settings top_p
        """
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature or settings.ollama_temperature,
                "top_p": top_p or settings.ollama_top_p,
                "num_predict": 1024,
            },
            "format": "json",
        }

        start = time.time()
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()

            elapsed = time.time() - start
            raw_content = data.get("message", {}).get("content", "")

            # Log raw response for debugging
            self._log_raw(raw_content, elapsed)

            logger.info(
                f"Ollama response received | model={self.model} | "
                f"elapsed={elapsed:.1f}s | tokens={data.get('eval_count', '?')}"
            )
            return raw_content

        except httpx.TimeoutException:
            elapsed = time.time() - start
            logger.error(
                f"Ollama timeout after {elapsed:.1f}s "
                f"(limit={self.timeout}s) — forcing HOLD"
            )
            return None

        except httpx.ConnectError:
            logger.error(
                f"Cannot connect to Ollama at {self.base_url} — "
                "is Ollama running? forcing HOLD"
            )
            return None

        except Exception as exc:
            logger.error(f"Ollama request error: {exc}")
            return None

    def _log_raw(self, content: str, elapsed: float) -> None:
        """Append raw LLM response to debug log file."""
        try:
            import os
            os.makedirs("logs", exist_ok=True)
            with open("logs/raw_llm.log", "a", encoding="utf-8") as f:
                f.write(f"\n{'='*60}\n")
                f.write(f"[{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}] "
                        f"model={self.model} elapsed={elapsed:.1f}s\n")
                f.write(content)
                f.write("\n")
        except Exception:
            pass

    def is_available(self) -> bool:
        """Quick health check — returns True if Ollama is reachable."""
        try:
            with httpx.Client(timeout=5) as client:
                resp = client.get(f"{self.base_url}/api/tags")
                return resp.status_code == 200
        except Exception:
            return False

    def list_models(self) -> List[str]:
        """Return list of available model names from Ollama."""
        try:
            with httpx.Client(timeout=5) as client:
                resp = client.get(f"{self.base_url}/api/tags")
                data = resp.json()
                return [m["name"] for m in data.get("models", [])]
        except Exception:
            return []


# Singleton
ollama_client = OllamaClient()
