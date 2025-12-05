# API Reference

The Federated Learning Platform exposes a RESTful API for managing federated learning workflows.

## Base URL

```
Production: https://api.fl-platform.example.com
Development: http://localhost:8000
```

## Authentication

All API requests require authentication using JWT Bearer tokens.

### Obtaining a Token

```bash
POST /api/v1/auth/login
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "your-password"
}
```

Response:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "expires_in": 1800
}
```

### Using the Token

```bash
curl -H "Authorization: Bearer <access_token>" \
  https://api.fl-platform.example.com/api/v1/consortia
```

## Endpoints

### Health

#### GET /health

Check service health.

**Response:**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "environment": "production",
  "timestamp": "2024-12-03T10:30:00Z"
}
```

---

### Consortia

#### GET /api/v1/consortia

List all consortia.

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| page | int | Page number (default: 1) |
| page_size | int | Items per page (default: 20) |
| status | string | Filter by status |

**Response:**
```json
{
  "items": [
    {
      "id": "uuid",
      "name": "Healthcare Consortium",
      "description": "Hospital network for medical ML",
      "industry": "healthcare",
      "status": "active",
      "created_at": "2024-12-01T00:00:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

#### POST /api/v1/admin/consortia

Create a new consortium. **Requires admin role.**

**Request Body:**
```json
{
  "name": "Healthcare Consortium",
  "description": "Hospital network for collaborative ML",
  "industry": "healthcare",
  "config": {
    "dp_enabled": true,
    "min_clients": 3,
    "aggregation_method": "fedavg"
  }
}
```

---

### Clients

#### POST /api/v1/clients/register

Register a new FL client.

**Request Body:**
```json
{
  "name": "Hospital A Client",
  "description": "On-premises client for Hospital A",
  "consortium_id": "uuid",
  "capabilities": {
    "cpu_cores": 8,
    "memory_gb": 32,
    "gpu_available": true,
    "gpu_model": "NVIDIA A100",
    "framework": "pytorch",
    "dp_enabled": true
  },
  "public_key": "-----BEGIN PUBLIC KEY-----\n..."
}
```

**Response:**
```json
{
  "client_id": "client_abc123",
  "client_secret": "flc_xyz789...",
  "coordinator_url": "https://api.fl-platform.example.com",
  "aggregator_url": "https://agg.fl-platform.example.com",
  "message": "Client registered successfully"
}
```

#### POST /api/v1/clients/heartbeat

Send client heartbeat/status update.

**Request Body:**
```json
{
  "status": "active",
  "data_samples_count": 50000,
  "capabilities": {
    "gpu_memory_available_gb": 28.5
  },
  "metrics": {
    "cpu_usage_percent": 45,
    "memory_usage_percent": 62
  }
}
```

---

### Models

#### GET /api/v1/models

List models in the registry.

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| consortium_id | uuid | Filter by consortium |
| status | string | Filter by status |
| framework | string | Filter by framework |

#### POST /api/v1/models

Create a new model.

**Request Body:**
```json
{
  "name": "fraud-detection-v1",
  "description": "Fraud detection model for banking consortium",
  "consortium_id": "uuid",
  "framework": "pytorch",
  "architecture": {
    "type": "transformer",
    "layers": [
      {"type": "embedding", "dim": 128},
      {"type": "transformer_encoder", "heads": 8},
      {"type": "linear", "out_features": 2}
    ],
    "num_parameters": 1500000
  },
  "hyperparameters": {
    "learning_rate": 0.001,
    "batch_size": 64,
    "epochs_per_round": 2
  }
}
```

#### GET /api/v1/models/{model_id}/download

Get download URL for model weights.

**Response:**
```json
{
  "model_id": "uuid",
  "version": 5,
  "download_url": "https://storage.example.com/models/...",
  "file_hash": "sha256:abc123...",
  "file_size_bytes": 15000000,
  "expires_at": "2024-12-03T11:00:00Z"
}
```

---

### Rounds

#### GET /api/v1/rounds

List training rounds.

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| model_id | uuid | Filter by model |
| status | string | Filter by status |

#### POST /api/v1/rounds

Create a new training round.

**Request Body:**
```json
{
  "model_id": "uuid",
  "min_clients": 3,
  "max_clients": 10,
  "timeout_seconds": 3600,
  "config": {
    "epochs_per_round": 2,
    "batch_size": 32,
    "learning_rate": 0.001,
    "aggregation_method": "fedavg",
    "dp_enabled": true,
    "dp_epsilon": 1.0,
    "dp_delta": 1e-5
  }
}
```

#### POST /api/v1/rounds/{round_id}/start

Start a training round.

**Request Body:**
```json
{
  "client_ids": ["uuid1", "uuid2", "uuid3"],
  "force_start": false
}
```

**Response:**
```json
{
  "round_id": "uuid",
  "round_number": 5,
  "status": "training",
  "selected_clients": ["uuid1", "uuid2", "uuid3"],
  "model_version": 4,
  "config": {...},
  "message": "Round started successfully"
}
```

#### POST /api/v1/rounds/{round_id}/submit

Submit model update (for clients).

**Request Body:**
```json
{
  "round_id": "uuid",
  "samples_used": 10000,
  "training_time_seconds": 120.5,
  "local_metrics": {
    "loss": 0.15,
    "accuracy": 0.92
  },
  "update_hash": "sha256:xyz789...",
  "encrypted_update": "base64-encoded-encrypted-model-update"
}
```

---

### Admin

#### GET /api/v1/admin/metrics

Get platform metrics. **Requires admin role.**

**Response:**
```json
{
  "total_consortia": 5,
  "total_clients": 45,
  "active_clients": 38,
  "total_models": 12,
  "total_rounds": 250,
  "completed_rounds": 230,
  "failed_rounds": 15,
  "avg_round_duration_seconds": 180.5
}
```

#### GET /api/v1/admin/audit-logs

Get audit logs. **Requires admin role.**

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| start_date | datetime | Filter from date |
| end_date | datetime | Filter to date |
| action | string | Filter by action |
| user_id | uuid | Filter by user |

---

## Error Responses

All errors follow this format:

```json
{
  "success": false,
  "error": "Error message",
  "error_code": "VALIDATION_ERROR",
  "details": {
    "field": "email",
    "message": "Invalid email format"
  },
  "timestamp": "2024-12-03T10:30:00Z"
}
```

### Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| UNAUTHORIZED | 401 | Missing or invalid token |
| FORBIDDEN | 403 | Insufficient permissions |
| NOT_FOUND | 404 | Resource not found |
| VALIDATION_ERROR | 422 | Invalid request data |
| RATE_LIMITED | 429 | Too many requests |
| INTERNAL_ERROR | 500 | Server error |

---

## Rate Limiting

- **Default**: 100 requests per minute
- **Burst**: 20 requests
- Headers included in response:
  - `X-RateLimit-Limit`: Request limit
  - `X-RateLimit-Remaining`: Remaining requests
  - `X-RateLimit-Reset`: Reset timestamp

---

## Webhooks

Configure webhooks to receive event notifications.

### Events

- `round.started`
- `round.completed`
- `round.failed`
- `client.registered`
- `client.disconnected`
- `model.version_created`

### Payload Example

```json
{
  "event": "round.completed",
  "timestamp": "2024-12-03T10:30:00Z",
  "data": {
    "round_id": "uuid",
    "model_id": "uuid",
    "round_number": 5,
    "participants": 5,
    "global_metrics": {
      "accuracy": 0.95,
      "loss": 0.05
    }
  }
}
```
