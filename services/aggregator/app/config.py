"""
Configuration for Aggregator Service
"""
from pydantic_settings import BaseSettings
from typing import Optional
from functools import lru_cache


class Settings(BaseSettings):
    """Aggregator settings"""
    
    # Application
    APP_NAME: str = "FL Aggregator"
    APP_ENV: str = "development"
    DEBUG: bool = False
    
    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8001
    
    # Coordinator
    COORDINATOR_URL: str = "http://localhost:8000"
    
    # Model Registry
    MODEL_REGISTRY_URL: str = "http://localhost:8002"
    
    # Secure Aggregation
    AGGREGATION_TYPE: str = "mpc"  # mpc or tee
    MIN_CLIENTS_FOR_AGGREGATION: int = 2
    
    # MPC Settings
    MPC_THRESHOLD: int = 2
    MPC_PRIME_BITS: int = 127
    
    # TEE Settings
    TEE_TYPE: str = "sgx"  # sgx or nitro
    TEE_ENCLAVE_PATH: Optional[str] = None
    
    # Security
    SIGNING_KEY_PATH: str = "/etc/fl/signing_key.pem"
    VERIFICATION_KEY_PATH: str = "/etc/fl/verification_key.pem"
    
    # Storage
    REDIS_URL: str = "redis://localhost:6379/1"
    
    # Timeouts
    AGGREGATION_TIMEOUT_SECONDS: int = 300
    
    class Config:
        env_file = ".env"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
