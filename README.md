# Federated Learning Platform

A production-grade, enterprise-ready Federated Learning platform for secure, privacy-preserving machine learning across organizations.

## Overview

This platform enables **banks, hospitals, telcos**, and other data-sensitive organizations to collaboratively train ML models without sharing raw data. Each participant trains models locally on their private data and shares only encrypted model updates.

### Key Features

- **Privacy-Preserving**: Data never leaves the client premises
- **Secure Aggregation**: MPC and TEE-based aggregation options
- **Differential Privacy**: Built-in DP support via Opacus
- **Enterprise-Ready**: RBAC, audit logging, compliance tools
- **Scalable**: Kubernetes-native, horizontally scalable
- **Framework Agnostic**: Supports PyTorch, TensorFlow, ONNX

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         Control Plane                                │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐ │
│  │   Coordinator   │    │  Model Registry │    │   DP Audit      │ │
│  │   (FastAPI)     │◄──►│   (Versioning)  │◄──►│   (Compliance)  │ │
│  └────────┬────────┘    └─────────────────┘    └─────────────────┘ │
└───────────┼─────────────────────────────────────────────────────────┘
            │
            │ gRPC/HTTPS
            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       Aggregation Plane                              │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │              Secure Aggregator (MPC/TEE)                     │   │
│  │   • Collects encrypted updates                               │   │
│  │   • Performs secure aggregation                              │   │
│  │   • Signs aggregated model                                   │   │
│  └─────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
            │
            │ Encrypted Updates
            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        Data Plane (On-Premises)                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │  Client A    │  │  Client B    │  │  Client C    │   ...        │
│  │  (Hospital)  │  │  (Bank)      │  │  (Telco)     │              │
│  │              │  │              │  │              │              │
│  │ ┌──────────┐ │  │ ┌──────────┐ │  │ ┌──────────┐ │              │
│  │ │Local Data│ │  │ │Local Data│ │  │ │Local Data│ │              │
│  │ └──────────┘ │  │ └──────────┘ │  │ └──────────┘ │              │
│  └──────────────┘  └──────────────┘  └──────────────┘              │
└─────────────────────────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.11+
- Kubernetes (for production)

### Development Setup

```bash
# Clone the repository
git clone https://github.com/your-org/federated-platform.git
cd federated-platform

# Start infrastructure with Docker Compose
cd infra/docker
docker-compose up -d

# Install coordinator dependencies
cd ../../services/coordinator
pip install -r requirements.txt

# Run coordinator
uvicorn app.main:app --reload

# In another terminal, run aggregator
cd ../aggregator
pip install -r requirements.txt
uvicorn app.main:app --port 8001 --reload
```

### Production Deployment

```bash
# Deploy with Helm
helm repo add fl-platform https://charts.example.com/fl-platform
helm install fl-platform fl-platform/fl-platform \
  -f values-production.yaml \
  --namespace fl-production
```

## Components

### 1. Coordinator Service

The control plane that orchestrates FL rounds:

- **Round Scheduling**: Manages training round lifecycle
- **Client Management**: Onboarding, authentication, selection
- **Model Registry**: Version control for global models
- **Audit Logging**: Compliance and audit trails

```python
# Start a training round
POST /api/v1/rounds
{
  "model_id": "uuid",
  "consortium_id": "uuid",
  "config": {
    "num_local_epochs": 5,
    "batch_size": 32,
    "learning_rate": 0.01,
    "min_clients": 3
  }
}
```

### 2. Aggregator Service

Performs secure aggregation of model updates:

- **MPC Mode**: Multi-party computation for trustless aggregation
- **TEE Mode**: Intel SGX / AWS Nitro enclave-based aggregation
- **Attestation**: Remote attestation for trust verification

### 3. Client Agent

On-premises agent that runs at each participating organization:

- **Local Training**: Trains on private data
- **Differential Privacy**: Applies DP noise via Opacus
- **Encryption**: Encrypts model updates before transmission
- **Attestation**: Proves execution integrity

```bash
# Run client agent
python -m agent.main --config config.yaml
```

## Security & Privacy

### Privacy Guarantees

| Feature | Description |
|---------|-------------|
| **Data Locality** | Raw data never leaves client premises |
| **Secure Aggregation** | Individual updates not visible to server |
| **Differential Privacy** | Mathematically bounded privacy loss |
| **Encryption** | End-to-end encryption of updates |

### Differential Privacy

```python
# Client-side DP configuration
dp_config = {
    "enabled": True,
    "noise_multiplier": 1.0,
    "max_grad_norm": 1.0,
    "delta": 1e-5
}
```

### RBAC Permissions

```python
ADMIN: ["*"]
CONSORTIUM_ADMIN: ["rounds:*", "clients:*", "models:*"]
CLIENT_MANAGER: ["rounds:read", "clients:*", "models:read"]
VIEWER: ["rounds:read", "clients:read", "models:read"]
```

## Configuration

### Coordinator Configuration

```yaml
# Environment variables
DATABASE_URL: postgresql+asyncpg://user:pass@host:5432/db
REDIS_URL: redis://localhost:6379/0
KAFKA_BOOTSTRAP_SERVERS: localhost:9092
SECRET_KEY: your-secret-key
JWT_SECRET: your-jwt-secret

# FL Settings
DEFAULT_MIN_CLIENTS: 2
SECURE_AGG_TYPE: mpc  # or 'tee'
DP_ENABLED: true
DP_EPSILON: 1.0
```

### Client Agent Configuration

```yaml
# config.yaml
client_id: "client_001"
organization: "Hospital A"
coordinator_url: "https://fl.example.com"
aggregator_url: "https://fl.example.com:8001"
api_key: "${FL_API_KEY}"

dp_config:
  enabled: true
  noise_multiplier: 1.0
  max_grad_norm: 1.0
```

## API Reference

### Rounds API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/rounds` | POST | Create new round |
| `/api/v1/rounds` | GET | List rounds |
| `/api/v1/rounds/{id}` | GET | Get round details |
| `/api/v1/rounds/{id}/start` | POST | Start round |
| `/api/v1/rounds/{id}/metrics` | GET | Get round metrics |

### Clients API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/clients/register` | POST | Register new client |
| `/api/v1/clients` | GET | List clients |
| `/api/v1/clients/{id}/heartbeat` | POST | Client heartbeat |
| `/api/v1/clients/{id}/activate` | POST | Activate client |

### Models API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/models` | POST | Create model |
| `/api/v1/models` | GET | List models |
| `/api/v1/models/{id}` | GET | Get model details |
| `/api/v1/models/{id}/deploy` | POST | Deploy model |

## Monitoring

### Metrics

The platform exports Prometheus metrics:

- `fl_active_clients`: Number of active clients
- `fl_rounds_completed_total`: Total completed rounds
- `fl_round_duration_seconds`: Round duration histogram
- `fl_dp_epsilon_spent`: Privacy budget consumption
- `fl_aggregation_time_seconds`: Aggregation latency

### Grafana Dashboards

Pre-built dashboards available in `monitoring/grafana/dashboards/`:

- FL Platform Overview
- Privacy Budget Tracking
- Client Health Monitoring
- Model Performance

## Examples

### Hospital Consortium (Medical Imaging)

```python
# See services/examples/hospital/example_client.py
client = HospitalFLClient(
    hospital_id="hospital_001",
    data_dir="/path/to/imaging/data"
)
await client.run()
```

### Bank Consortium (Fraud Detection)

```python
# See services/examples/bank/example_client.py
client = BankFLClient(
    bank_id="bank_001",
    config={"dp_enabled": True}
)
await client.run()
```

## Testing

```bash
# Run unit tests
pytest tests/unit -v

# Run integration tests
pytest tests/integration -v

# Run with coverage
pytest --cov=services --cov-report=html
```

## License

MIT License - see LICENSE file.

## Contributing

See CONTRIBUTING.md for guidelines.

## Support

- Documentation: https://docs.fl-platform.example.com
- Issues: GitHub Issues
- Email: support@fl-platform.example.com
