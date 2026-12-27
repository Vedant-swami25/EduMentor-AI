from typing import List, Optional
import httpx
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("embeddings")


class EmbeddingService:
    """Service for generating embeddings and vector search."""
    
    def __init__(self):
        self.model = settings.DEFAULT_EMBEDDING_MODEL or "text-embedding-3-small"
        self.dimensions = settings.VECTOR_DIMENSIONS or 1536
        self.api_key = settings.OPENAI_API_KEY
        self.base_url = "https://api.openai.com/v1"
        
        # Alternative: use Mistral embeddings if OpenAI not available
        self.mistral_api_key = settings.MISTRAL_API_KEY
        self.use_mistral = bool(self.mistral_api_key) and not self.api_key
        
        if self.use_mistral:
            self.mistral_model = "mistral-embed"
            self.mistral_base_url = "https://api.mistral.ai/v1"
    
    async def embed_text(self, text: str) -> List[float]:
        """Generate embedding for a single text."""
        embeddings = await self.embed_texts([text])
        return embeddings[0] if embeddings else []
    
    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts."""
        if not texts:
            return []
        
        if self.use_mistral:
            return await self._embed_mistral(texts)
        else:
            return await self._embed_openai(texts)
    
    async def _embed_openai(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings using OpenAI API."""
        if not self.api_key:
            logger.error("openai_api_key_not_configured")
            return [[] for _ in texts]
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        
        payload = {
            "model": self.model,
            "input": texts,
            "encoding_format": "float",
        }
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                response = await client.post(
                    f"{self.base_url}/embeddings",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                return [item["embedding"] for item in data["data"]]
            except httpx.HTTPStatusError as e:
                logger.error("openai_embedding_http_error", status_code=e.response.status_code, error=e.response.text)
                return [[] for _ in texts]
            except Exception as e:
                logger.error("openai_embedding_error", error=str(e))
                return [[] for _ in texts]
    
    async def _embed_mistral(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings using Mistral API."""
        if not self.mistral_api_key:
            logger.error("mistral_api_key_not_configured")
            return [[] for _ in texts]
        
        headers = {
            "Authorization": f"Bearer {self.mistral_api_key}",
            "Content-Type": "application/json",
        }
        
        payload = {
            "model": self.mistral_model,
            "input": texts,
        }
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                response = await client.post(
                    f"{self.mistral_base_url}/embeddings",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                return [item["embedding"] for item in data["data"]]
            except httpx.HTTPStatusError as e:
                logger.error("mistral_embedding_http_error", status_code=e.response.status_code, error=e.response.text)
                return [[] for _ in texts]
            except Exception as e:
                logger.error("mistral_embedding_error", error=str(e))
                return [[] for _ in texts]
    
    def get_dimensions(self) -> int:
        """Get embedding dimensions."""
        return self.dimensions
    
    def get_model_name(self) -> str:
        """Get the model name being used."""
        return self.mistral_model if self.use_mistral else self.model