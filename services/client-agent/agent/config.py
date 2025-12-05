"""
Configuration for FL Client Agent
"""
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional
from pathlib import Path
import yaml
import os


class DPConfig(BaseModel):
    """Differential Privacy configuration"""
    enabled: bool = False
    noise_multiplier: float = 1.0
    max_grad_norm: float = 1.0
    delta: float = 1e-5


class ModelConfig(BaseModel):
    """Model architecture configuration"""
    architecture: str = "simple_cnn"
    input_dim: int = 784
    hidden_dims: list = [256, 128]
    output_dim: int = 10


class ClientConfig(BaseModel):
    """FL Client Agent configuration"""
    
    # Identity
    client_id: str
    organization: str = "default"
    
    # Server URLs
    coordinator_url: str = "http://localhost:8000"
    aggregator_url: str = "http://localhost:8001"
    
    # Authentication
    api_key: str
    
    # Data
    data_path: str = "./data"
    
    # Model
    model_config: ModelConfig = ModelConfig()
    
    # Privacy
    dp_config: DPConfig = DPConfig()
    
    # Timing
    heartbeat_interval: int = Field(default=60, ge=10, le=600)
    poll_interval: int = Field(default=30, ge=5, le=300)
    
    # Retry
    max_retries: int = 3
    retry_delay: int = 5
    
    # Compression
    compression_enabled: bool = False
    compression_ratio: float = 0.1
    
    # Logging
    log_level: str = "INFO"
    log_file: Optional[str] = None
    
    # Hardware
    use_gpu: bool = True
    num_workers: int = 4


def load_config(config_path: str = None) -> ClientConfig:
    """
    Load configuration from file or environment
    
    Priority: file -> environment -> defaults
    """
    config_data = {}
    
    # Load from file if provided
    if config_path:
        path = Path(config_path)
        if path.exists():
            with open(path) as f:
                if path.suffix in ['.yaml', '.yml']:
                    config_data = yaml.safe_load(f)
                elif path.suffix == '.json':
                    import json
                    config_data = json.load(f)
    
    # Override with environment variables
    env_mapping = {
        'FL_CLIENT_ID': 'client_id',
        'FL_ORGANIZATION': 'organization',
        'FL_COORDINATOR_URL': 'coordinator_url',
        'FL_AGGREGATOR_URL': 'aggregator_url',
        'FL_API_KEY': 'api_key',
        'FL_DATA_PATH': 'data_path',
        'FL_HEARTBEAT_INTERVAL': 'heartbeat_interval',
        'FL_POLL_INTERVAL': 'poll_interval',
        'FL_DP_ENABLED': 'dp_config.enabled',
        'FL_LOG_LEVEL': 'log_level'
    }
    
    for env_var, config_key in env_mapping.items():
        value = os.environ.get(env_var)
        if value:
            if '.' in config_key:
                # Nested config
                parts = config_key.split('.')
                if parts[0] not in config_data:
                    config_data[parts[0]] = {}
                config_data[parts[0]][parts[1]] = value
            else:
                config_data[config_key] = value
    
    # Convert types
    if 'heartbeat_interval' in config_data:
        config_data['heartbeat_interval'] = int(config_data['heartbeat_interval'])
    if 'poll_interval' in config_data:
        config_data['poll_interval'] = int(config_data['poll_interval'])
    
    return ClientConfig(**config_data)


# Example config file template
EXAMPLE_CONFIG = """
# FL Client Agent Configuration

# Client identity
client_id: "client_001"
organization: "Hospital A"

# Server URLs
coordinator_url: "https://fl.example.com"
aggregator_url: "https://fl.example.com:8001"

# Authentication
api_key: "${FL_API_KEY}"

# Local data path
data_path: "/data/training"

# Model configuration
model_config:
  architecture: "simple_cnn"
  input_dim: 784
  output_dim: 10

# Differential Privacy
dp_config:
  enabled: true
  noise_multiplier: 1.0
  max_grad_norm: 1.0
  delta: 1e-5

# Timing
heartbeat_interval: 60
poll_interval: 30

# Compression
compression_enabled: true
compression_ratio: 0.1

# Logging
log_level: "INFO"
log_file: "/var/log/fl-agent/agent.log"

# Hardware
use_gpu: true
num_workers: 4
"""
