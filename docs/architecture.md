# Federated Learning Platform Architecture

## Overview

The Federated Learning Platform is a production-grade system designed for privacy-preserving machine learning across organizational consortia. This document describes the system architecture, component interactions, and design decisions.

## System Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           Load Balancer / API Gateway                     │
└───────────────────────────────────┬─────────────────────────────────────┘
                                    │
        ┌───────────────────────────┼───────────────────────────┐
        │                           │                           │
        ▼                           ▼                           ▼
┌───────────────┐         ┌───────────────┐         ┌───────────────┐
│  Coordinator  │         │  Aggregator   │         │ Model Registry │
│   Service     │◄───────►│   Service     │◄───────►│    Service     │
│  (FastAPI)    │         │  (FastAPI)    │         │   (FastAPI)    │
└───────┬───────┘         └───────┬───────┘         └───────┬───────┘
        │                         │                         │
        │         ┌───────────────┴───────────────┐         │
        │         │                               │         │
        ▼         ▼                               ▼         ▼
┌───────────────────────┐               ┌───────────────────────┐
│     PostgreSQL        │               │    Object Storage     │
│   (Metadata Store)    │               │   (S3/MinIO/Local)    │
└───────────────────────┘               └───────────────────────┘
        │
        ▼
┌───────────────────────┐
│       Redis           │
│   (Cache/Sessions)    │
└───────────────────────┘

                    ┌─────────────────────────────────┐
                    │         Client Network          │
                    └─────────────────────────────────┘
                                    │
        ┌───────────────────────────┼───────────────────────────┐
        │                           │                           │
        ▼                           ▼                           ▼
┌───────────────┐         ┌───────────────┐         ┌───────────────┐
│ Client Agent  │         │ Client Agent  │         │ Client Agent  │
│  (Hospital A) │         │  (Hospital B) │         │   (Bank C)    │
└───────────────┘         └───────────────┘         └───────────────┘
        │                           │                           │
        ▼                           ▼                           ▼
┌───────────────┐         ┌───────────────┐         ┌───────────────┐
│  Local Data   │         │  Local Data   │         │  Local Data   │
│ (Never Leaves)│         │ (Never Leaves)│         │ (Never Leaves)│
└───────────────┘         └───────────────┘         └───────────────┘
```

## Core Components

### 1. Coordinator Service

The central orchestration service responsible for:

- **Round Management**: Creating, starting, and monitoring FL training rounds
- **Client Management**: Registration, authentication, and lifecycle management
- **Model Registry**: Model metadata and version tracking
- **Authentication**: JWT-based auth with RBAC (admin, consortium_owner, data_provider)

**Technology Stack:**
- FastAPI for REST API
- SQLAlchemy for ORM
- PostgreSQL for persistence
- Redis for caching and sessions

**Key Endpoints:**
- `POST /api/v1/rounds` - Create new training round
- `GET /api/v1/clients` - List registered clients
- `POST /api/v1/models` - Register new model

### 2. Aggregator Service

Performs secure model aggregation:

- **MPC-based Secure Aggregation**: Multi-party computation for privacy
- **TEE Support**: Intel SGX and AWS Nitro Enclaves
- **FedAvg/FedProx**: Standard aggregation algorithms

**Privacy Guarantees:**
- Individual updates are never seen in plaintext
- Threshold-based reconstruction (k-of-n)
- Forward secrecy through ephemeral keys

### 3. Client Agent

On-premises component deployed at data providers:

- **Flower Integration**: Uses Flower framework for FL
- **Differential Privacy**: Opacus integration for DP-SGD
- **Local Training**: Trains on local data
- **Secure Communication**: mTLS and encrypted updates

**Capabilities:**
- PyTorch and TensorFlow support
- GPU acceleration
- Privacy budget tracking

### 4. Model Registry

Stores and versions trained models:

- **Version Control**: Semantic versioning for models
- **Artifact Storage**: S3-compatible storage
- **Metadata Tracking**: Metrics, provenance, lineage

## Data Flow

### Training Round Lifecycle

```
1. ROUND CREATION
   Coordinator ──► Create Round ──► Select Clients

2. CLIENT NOTIFICATION
   Coordinator ──► Notify Clients ──► Distribute Model

3. LOCAL TRAINING
   Client Agent ──► Load Model
                ──► Train on Local Data (with DP)
                ──► Encrypt Update

4. UPDATE SUBMISSION
   Client Agent ──► Submit Encrypted Update ──► Aggregator

5. SECURE AGGREGATION
   Aggregator ──► Collect Updates
             ──► Verify Threshold Met
             ──► Perform MPC Aggregation
             ──► Produce Global Model

6. MODEL UPDATE
   Aggregator ──► New Model Version ──► Model Registry
             ──► Notify Coordinator

7. ROUND COMPLETION
   Coordinator ──► Update Round Status
               ──► Record Metrics
               ──► Notify Clients
```

## Security Architecture

### Authentication & Authorization

```
┌─────────────────────────────────────────────────────────┐
│                    Security Layers                       │
├─────────────────────────────────────────────────────────┤
│  Layer 1: TLS/mTLS                                      │
│  - All traffic encrypted in transit                      │
│  - Client certificate validation                         │
├─────────────────────────────────────────────────────────┤
│  Layer 2: JWT Authentication                            │
│  - Short-lived access tokens (30 min)                   │
│  - Refresh token rotation                               │
├─────────────────────────────────────────────────────────┤
│  Layer 3: RBAC                                          │
│  - admin: Full platform access                          │
│  - consortium_owner: Manage consortium resources        │
│  - data_provider: Participate in training               │
├─────────────────────────────────────────────────────────┤
│  Layer 4: Secure Aggregation                            │
│  - MPC for gradient privacy                             │
│  - TEE for computation confidentiality                  │
├─────────────────────────────────────────────────────────┤
│  Layer 5: Differential Privacy                          │
│  - Per-sample gradient clipping                         │
│  - Calibrated noise addition                            │
│  - Privacy budget tracking                              │
└─────────────────────────────────────────────────────────┘
```

### Privacy Guarantees

1. **Data Never Leaves**: Raw data stays on-premises
2. **Gradient Privacy**: Secure aggregation protects individual updates
3. **Differential Privacy**: Provable privacy bounds (ε, δ)
4. **Audit Trail**: Complete logging for compliance

## Deployment Architecture

### Kubernetes Deployment

```yaml
Production Cluster:
├── Namespace: fl-platform
│   ├── Deployment: coordinator (3 replicas)
│   ├── Deployment: aggregator (2 replicas)
│   ├── Deployment: model-registry (2 replicas)
│   ├── StatefulSet: postgresql (1 primary + 2 replicas)
│   ├── StatefulSet: redis (sentinel mode)
│   └── CronJob: backup
├── Namespace: monitoring
│   ├── Deployment: prometheus
│   ├── Deployment: grafana
│   └── DaemonSet: node-exporter
└── Namespace: ingress
    └── Deployment: nginx-ingress
```

### High Availability

- **Coordinator**: 3+ replicas with leader election
- **Aggregator**: Stateless, horizontally scalable
- **Database**: Primary-replica with automatic failover
- **Cache**: Redis Sentinel for HA

## Performance Considerations

### Scalability Targets

| Metric | Target |
|--------|--------|
| Concurrent Clients | 1,000+ |
| Rounds per Hour | 100+ |
| Model Size | Up to 1GB |
| API Latency (p99) | < 100ms |

### Optimization Strategies

1. **Connection Pooling**: Database and Redis connections pooled
2. **Async Processing**: Non-blocking I/O throughout
3. **Caching**: Aggressive caching of model metadata
4. **Compression**: gRPC streaming for large updates

## Monitoring & Observability

### Metrics (Prometheus)

- `fl_rounds_total`: Total rounds by status
- `fl_clients_active`: Currently active clients
- `fl_aggregation_duration_seconds`: Aggregation time
- `fl_model_size_bytes`: Model artifact sizes

### Logging (Structured JSON)

```json
{
  "timestamp": "2024-12-03T10:30:00Z",
  "level": "INFO",
  "service": "coordinator",
  "request_id": "abc-123",
  "message": "Round completed",
  "round_id": "uuid",
  "participants": 5,
  "duration_seconds": 120
}
```

### Alerting

- Round failure rate > 10%
- Client dropout > 30%
- Aggregation timeout
- Privacy budget exhausted

## Future Roadmap

1. **Cross-silo FL**: Support for hierarchical aggregation
2. **Asynchronous FL**: Remove synchronization barriers
3. **Model Compression**: Gradient quantization and sparsification
4. **AutoML**: Automated hyperparameter tuning
5. **Fairness**: Bias detection and mitigation
