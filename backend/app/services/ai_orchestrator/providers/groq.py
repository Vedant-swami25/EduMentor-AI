import httpx
from typing import Type, TypeVar, Dict, Any, Optional

from pydantic import BaseModel

from app.services.ai_orchestrator.providers.base import AIProvider
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("groq")

T = TypeVar('T', bound=BaseModel)


class GroqProvider(AIProvider):
    """Groq provider - Fast support for classification, intent detection, lightweight tasks."""
    
    name = "groq"
    
    def __init__(self):
        self._model = settings.GROQ_MODEL or "llama-3.1-70b-versatile"
        self._api_key = settings.GROQ_API_KEY
        self._base_url = "https://api.groq.com/openai/v1"
    
    @property
    def model(self) -> str:
        return self._model
    
    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)
    
    async def generate(self, prompt: str, **kwargs) -> str:
        """Generate text response using Groq (fast)."""
        if not self.is_configured:
            raise ValueError("Groq not configured")
        
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        
        payload = {
            "model": self._model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "max_tokens": kwargs.get("max_tokens", 2000),
            "temperature": kwargs.get("temperature", 0.5),
        }
        
        async with httpx.AsyncClient(timeout=60.0) as client:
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
                logger.error("groq_http_error", status_code=e.response.status_code, error=e.response.text)
                raise
            except Exception as e:
                logger.error("groq_error", error=str(e))
                raise
    
    async def generate_structured(self, prompt: str, schema: Type[T], **kwargs) -> T:
        """Generate structured output using Groq."""
        if not self.is_configured:
            raise ValueError("Groq not configured")
        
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
            logger.error("groq_json_parse_error", error=str(e), response=response_text[:500])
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
            logger.error("groq_repair_failed", failed_response=failed_response[:500])
            raise ValueError("Failed to generate valid structured output")
    
    # Fast classification method
    async def classify_intent(self, text: str, categories: list[str]) -> str:
        """Fast intent classification."""
        prompt = f"""Classify the following text into one of these categories: {', '.join(categories)}

Text: {text}

Return ONLY the category name."""
        
        response = await self.generate(prompt, temperature=0.1, max_tokens=50)
        response = response.strip().lower()
        
        # Find best match
        for cat in categories:
            if cat.lower() in response:
                return cat
        return categories[0]  # Default