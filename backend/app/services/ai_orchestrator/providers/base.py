from abc import ABC, abstractmethod
from typing import List, Optional, Type, TypeVar, Dict, Any
from pydantic import BaseModel

T = TypeVar('T', bound=BaseModel)


class AIProvider(ABC):
    """Abstract base class for AI providers."""
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Provider name."""
        pass
    
    @property
    @abstractmethod
    def model(self) -> str:
        """Model name."""
        pass
    
    @property
    @abstractmethod
    def is_configured(self) -> bool:
        """Check if provider is configured."""
        pass
    
    @abstractmethod
    async def generate(self, prompt: str, **kwargs) -> str:
        """Generate text response."""
        pass
    
    @abstractmethod
    async def generate_structured(self, prompt: str, schema: Type[T], **kwargs) -> T:
        """Generate structured output matching schema."""
        pass
    
    def get_status(self) -> Dict[str, Any]:
        """Get provider status."""
        return {
            "name": self.name,
            "model": self.model,
            "configured": self.is_configured,
        }