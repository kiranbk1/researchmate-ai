from typing import List, Optional
import httpx
from fastapi import HTTPException, status

from app.core.config import settings


class OllamaService:
    """Handles communication with the local Ollama LLM service."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[float] = None,
    ):
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.model = model or settings.OLLAMA_MODEL
        self.timeout = timeout or settings.OLLAMA_TIMEOUT_SECONDS

    async def check_availability(self) -> bool:
        """Checks if the Ollama service is reachable and has the required model."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(f"{self.base_url}/api/tags")
                if res.status_code == 200:
                    data = res.json()
                    models = [m.get("name", "") for m in data.get("models", [])]
                    # Accept exact match or prefixed tag match (e.g. qwen2.5:3b or qwen2.5:3b-instruct)
                    model_available = any(
                        self.model == m or m.startswith(f"{self.model}:") or m.startswith(self.model)
                        for m in models
                    )
                    return model_available
                return False
        except Exception:
            return False

    async def generate_response(self, system_prompt: str, user_prompt: str) -> str:
        """
        Calls Ollama's chat API with system and user messages.
        Handles service unavailability and model errors gracefully without auto-downloading.
        """
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "options": {
                "temperature": 0.1,  # Low temperature for factual precision
                "top_p": 0.9,
            },
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, json=payload)

                if response.status_code == 404:
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail=(
                            f"Model '{self.model}' was not found in Ollama. "
                            f"Please ensure it is installed using 'ollama run {self.model}'."
                        ),
                    )

                if response.status_code != 200:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail=f"Ollama returned unexpected status code {response.status_code}: {response.text}",
                    )

                data = response.json()
                content = data.get("message", {}).get("content", "").strip()
                if not content:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="Ollama returned an empty response.",
                    )
                return content

        except httpx.ConnectError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    f"Could not connect to Ollama service at {self.base_url}. "
                    "Please ensure Ollama is installed and running on your system."
                ),
            )
        except httpx.TimeoutException:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail=f"Ollama service timed out after {self.timeout}s while generating response.",
            )
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Unexpected error communicating with Ollama: {str(e)}",
            )


ollama_service = OllamaService()

