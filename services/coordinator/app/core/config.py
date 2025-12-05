"""
Configuration settings for FL Coordinator
"""
from pydantic_settings import BaseSettings
from typing import List, Optional
from functools import lru_cache
import os

class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # Application
    APP_NAME: str = "FL Coordinator"
    APP_ENV: str = "development"
    DEBUG: bool = False
    SECRET_KEY: str = "your-secret-key-change-in-production"
    
    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4
    
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://fluser:flpass@localhost:5432/flplatform"
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 10
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Kafka
    KAFKA_BOOTSTRAP_SERVERS: str = "localhost:9092"
    KAFKA_TOPIC_ROUNDS: str = "fl.rounds"
    KAFKA_TOPIC_UPDATES: str = "fl.updates"
    KAFKA_TOPIC_METRICS: str = "fl.metrics"
    
    # Security
    JWT_SECRET: str = "jwt-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_HOURS: int = 24
    API_KEY_HEADER: str = "X-API-Key"
    
    # CORS
    ALLOWED_ORIGINS: List[str] = ["*"]
    
    # FL Configuration
    DEFAULT_NUM_ROUNDS: int = 10
    DEFAULT_MIN_CLIENTS: int = 2
    DEFAULT_CLIENT_FRACTION: float = 0.5
    MAX_ROUND_DURATION_SECONDS: int = 3600
    
    # Aggregator
    AGGREGATOR_URL: str = "http://localhost:8001"
    AGGREGATOR_TIMEOUT: int = 300
    
    # Model Registry
    MODEL_REGISTRY_URL: str = "http://localhost:8002"
    
    # Secure Aggregation
    SECURE_AGG_ENABLED: bool = True
    SECURE_AGG_TYPE: str = "mpc"  # mpc or tee
    
    # Differential Privacy
    DP_ENABLED: bool = True
    DP_EPSILON: float = 1.0
    DP_DELTA: float = 1e-5
    DP_MAX_GRAD_NORM: float = 1.0
    
    # Observability
    OTEL_EXPORTER_ENDPOINT: str = "http://localhost:4317"
    PROMETHEUS_PORT: int = 9090
    
    # Vault
    VAULT_ADDR: str = "http://localhost:8200"
    VAULT_TOKEN: Optional[str] = None
    
    class Config:
        env_file = ".env"
        case_sensitive = True

@lru_cache()
def get_settings() -> Settings:
    return Settings()

settings = get_settings()
