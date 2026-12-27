import google.generativeai as genai
from typing import Type, TypeVar, Dict, Any, Optional

from pydantic import BaseModel

from app.services.ai_orchestrator.providers.base import AIProvider
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("gemini")

T = TypeVar('T', bound=BaseModel)


class GeminiProvider(AIProvider):
    """Gemini provider - Supporting AI for future TTS/multimodal tasks."""
    
    name = "gemini"
    
    def __init__(self):
        self._model = settings.GEMINI_MODEL or "gemini-1.5-pro"
        self._api_key = settings.GEMINI_API_KEY
        self._configured = False
        
        if self._api_key:
            try:
                genai.configure(api_key=self._api_key)
                self._model_instance = genai.GenerativeModel(self._model)
                self._configured = True
            except Exception as e:
                logger.error("gemini_init_error", error=str(e))
    
    @property
    def model(self) -> str:
        return self._model
    
    @property
    def is_configured(self) -> bool:
        return self._configured
    
    async def generate(self, prompt: str, **kwargs) -> str:
        """Generate text response using Gemini."""
        if not self.is_configured:
            raise ValueError("Gemini not configured")
        
        try:
            generation_config = genai.types.GenerationConfig(
                max_output_tokens=kwargs.get("max_tokens", 4000),
                temperature=kwargs.get("temperature", 0.7),
                top_p=kwargs.get("top_p", 0.95),
            )
            
            response = await self._model_instance.generate_content_async(
                prompt,
                generation_config=generation_config,
            )
            return response.text
        except Exception as e:
            logger.error("gemini_error", error=str(e))
            raise
    
    async def generate_structured(self, prompt: str, schema: Type[T], **kwargs) -> T:
        """Generate structured output using Gemini."""
        if not self.is_configured:
            raise ValueError("Gemini not configured")
        
        import json
        schema_json = schema.model_json_schema()
        structured_prompt = f"""{prompt}

IMPORTANT: You must respond with a valid JSON object that matches the following schema:
```json
{schema_json}
```

Return ONLY the JSON object, no additional text."""
        
        try:
            generation_config = genai.types.GenerationConfig(
                max_output_tokens=kwargs.get("max_tokens", 4000),
                temperature=kwargs.get("temperature", 0.1),
            )
            
            response = await self._model_instance.generate_content_async(
                structured_prompt,
                generation_config=generation_config,
            )
            response_text = response.text
            
            try:
                response_text = response_text.strip()
                if response_text.startswith("```json"):
                    response_text = response_text[7:]
                if response_text.endswith("```"):
                    response_text = response_text[:-3]
                
                data = json.loads(response_text)
                return schema(**data)
            except json.JSONDecodeError as e:
                logger.error("gemini_json_parse_error", error=str(e), response=response_text[:500])
                return await self._repair_and_parse(prompt, schema, response_text)
        except Exception as e:
            logger.error("gemini_structured_error", error=str(e))
            raise
    
    async def _repair_and_parse(self, prompt: str, schema: Type[T], failed_response: str) -> T:
        """Attempt to repair malformed JSON."""
        import json
        repair_prompt = f"""The previous response was not valid JSON. Please fix it.

Original prompt:
{prompt}

Failed response:
{failed_response}

Schema:
{schema.model_json_schema()}

Return ONLY the corrected JSON object."""
        
        try:
            response = await self._model_instance.generate_content_async(repair_prompt)
            response_text = response.text
            
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            
            data = json.loads(response_text)
            return schema(**data)
        except Exception as e:
            logger.error("gemini_repair_failed", error=str(e))
            raise ValueError("Failed to generate valid structured output")
    
    # Future: TTS method placeholder
    async def text_to_speech(self, text: str, voice: str = "en-US-Neural") -> Optional[bytes]:
        """
        Generate speech from text (future Phase 3 implementation).
        Currently returns None as TTS is not implemented in Phase 2.
        """
        logger.warning("gemini_tts_not_implemented")
        return None