from typing import Optional
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    """
    Application settings and security validation.
    """
    
    # Securely map an optional GEMINI_API_KEY from the system environment
    # with no hardcoded fallbacks or default string literals.
    GEMINI_API_KEY: Optional[str] = None

# Create a global settings instance
settings = Settings()
