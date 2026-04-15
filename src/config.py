"""
Configuration management for RTA Email Triage System
"""

from pydantic_settings import BaseSettings
from typing import Optional
from pathlib import Path


class Settings(BaseSettings):
    """Application settings"""
    
    # API Keys
    OPENAI_API_KEY: str = ""
    GRAPH_API_TOKEN: Optional[str] = None
    
    # Azure AD / Outlook Configuration
    AZURE_CLIENT_ID: str = ""
    AZURE_CLIENT_SECRET: str = ""
    AZURE_TENANT_ID: str = "common"
    
    # Model Configuration
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    CLASSIFICATION_MODEL: str = "gpt-3.5-turbo"
    GENERATION_MODEL: str = "gpt-3.5-turbo"
    
    # RAG Configuration
    VECTOR_DB_PATH: str = "data/vector_store"
    TOP_K_DOCUMENTS: int = 3
    EMBEDDING_DIM: int = 1536
    CHUNK_SIZE: int = 500
    CHUNK_OVERLAP: int = 100
    
    # Compliance Configuration
    MIN_COMPLIANCE_CONFIDENCE: float = 0.8
    REQUIRE_SOURCE_VALIDATION: bool = True
    
    # Classification Configuration
    CLASSIFICATION_CONFIDENCE_THRESHOLD: float = 0.7
    CLASSIFICATION_LABELS: list = [
        "Transaction Rejection",
        "Bank Account Update",
        "Capital Gain Statement",
        "General Inquiry",
        "Contact Request",
        "Legal Heir Claim",
        "Unknown"
    ]
    
    # Database Configuration
    DB_PATH: str = "data/triage.db"
    
    # Email Configuration
    MAX_EMAIL_BODY_LENGTH: int = 5000
    SUPPORTED_LANGUAGES: list = ["en"]
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/triage_system.log"
    
    # Batch Processing
    BATCH_SIZE: int = 5
    MAX_RETRIES: int = 3
    
    # Feature Flags
    ENABLE_GRAPH_API: bool = False  # Set to True when configured
    ENABLE_RAG_STRICT_MODE: bool = True
    ENABLE_AUDIT_LOGGING: bool = True
    
    # Teams Configuration
    TEAMS_EMAIL_MAP: dict = {
        "Transaction Rejection": "transactions@rta.com",
        "Bank Account Update": "kyc@rta.com",
        "Capital Gain Statement": "reporting@rta.com",
        "Legal Heir Claim": "legal@rta.com",
        "General Inquiry": "support@rta.com",
        "Contact Request": "support@rta.com",
        "Unknown": "support@rta.com"
    }
    
    class Config:
        # Resolve .env from project root so values load even when server is
        # launched from a different working directory.
        env_file = str(Path(__file__).resolve().parents[1] / ".env")
        case_sensitive = True


# Global settings instance
settings = Settings()
