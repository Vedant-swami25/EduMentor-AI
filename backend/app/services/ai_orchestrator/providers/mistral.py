import httpx
from typing import Type, TypeVar, Dict, Any, Optional

from pydantic import BaseModel

from app.services.ai_orchestrator.providers.base import AIProvider
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("mistral")

T = TypeVar('T', bound=BaseModel)


class MistralProvider(AIProvider):
    """Mistral provider - Document specialist for OCR, parsing, structure extraction."""
    
    name = "mistral"
    
    def __init__(self):
        self._model = settings.MISTRAL_MODEL or "mistral-large-latest"
        self._api_key = settings.MISTRAL_API_KEY
        self._base_url = "https://api.mistral.ai/v1"
    
    @property
    def model(self) -> str:
        return self._model
    
    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)
    
    async def generate(self, prompt: str, **kwargs) -> str:
        """Generate text response using Mistral."""
        if not self.is_configured:
            raise ValueError("Mistral not configured")
        
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        
        payload = {
            "model": self._model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "max_tokens": kwargs.get("max_tokens", 4000),
            "temperature": kwargs.get("temperature", 0.3),  # Lower temp for document tasks
        }
        
        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
                response = await client.post(
                    f"{self._base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                return data["choices"][0]["message"]["content"]
            except httpx.HTTPStatusError as e:
                logger.error("mistral_http_error", status_code=e.response.status_code, error=e.response.text)
                raise
            except Exception as e:
                logger.error("mistral_error", error=str(e))
                raise
    
    async def generate_structured(self, prompt: str, schema: Type[T], **kwargs) -> T:
        """Generate structured output using Mistral with JSON schema."""
        if not self.is_configured:
            raise ValueError("Mistral not configured")
        
        schema_json = schema.model_json_schema()
        structured_prompt = f"""{prompt}

IMPORTANT: You must respond with a valid JSON object that matches the following schema:
```json
{schema_json}
```

Return ONLY the JSON object, no additional text."""
        
        response_text = await self.generate(structured_prompt, temperature=0.1, **kwargs)
        
        import json
        try:
            response_text = response_text.strip()
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            
            data = json.loads(response_text)
            return schema(**data)
        except json.JSONDecodeError as e:
            logger.error("mistral_json_parse_error", error=str(e), response=response_text[:500])
            return await self._repair_and_parse(prompt, schema, response_text)
    
    async def _repair_and_parse(self, prompt: str, schema: Type[T], failed_response: str) -> T:
        """Attempt to repair malformed JSON."""
        repair_prompt = f"""The previous response was not valid JSON. Please fix it.

Original prompt:
{prompt}

Failed response:
{failed_response}

Schema:
{schema.model_json_schema()}

Return ONLY the corrected JSON object."""
        
        response_text = await self.generate(repair_prompt, temperature=0.1)
        
        import json
        try:
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            data = json.loads(response_text)
            return schema(**data)
        except json.JSONDecodeError:
            logger.error("mistral_repair_failed", failed_response=failed_response[:500])
            raise ValueError("Failed to generate valid structured output")
    
    # OCR-specific method
    async def ocr_image(self, image_base64: str) -> Optional[str]:
        """Extract text from image using Mistral OCR."""
        if not self.is_configured:
            return None
        
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        
        payload = {
            "model": "mistral-ocr-latest",
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Extract all text from this educational document page. Preserve formatting, mathematical notation, and structure. Return only the extracted text."
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{image_base64}"
                            }
                        }
                    ]
                }
            ],
            "max_tokens": 4000,
        }
        
        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
                response = await client.post(
                    f"{self._base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                return data["choices"][0]["message"]["content"]
            except Exception as e:
                logger.error("mistral_ocr_error", error=str(e))
                return None