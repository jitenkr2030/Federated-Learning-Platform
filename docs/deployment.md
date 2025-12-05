# Deployment Guide

This guide covers deploying the Federated Learning Platform in various environments.

## Table of Contents

- [Prerequisites](#prerequisites)
- [Local Development](#local-development)
- [Docker Deployment](#docker-deployment)
- [Kubernetes Deployment](#kubernetes-deployment)
- [AWS Production Deployment](#aws-production-deployment)
- [Configuration](#configuration)
- [Monitoring Setup](#monitoring-setup)
- [Troubleshooting](#troubleshooting)

## Prerequisites

### Required Software

- Python 3.10+
- Docker 20.10+
- Docker Compose 2.0+
- kubectl 1.25+ (for Kubernetes)
- Helm 3.10+ (for Kubernetes)
- Terraform 1.5+ (for AWS)

### Hardware Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| Coordinator | 2 CPU, 4GB RAM | 4 CPU, 8GB RAM |
| Aggregator | 4 CPU, 8GB RAM | 8 CPU, 16GB RAM |
| PostgreSQL | 2 CPU, 4GB RAM | 4 CPU, 16GB RAM |
| Redis | 1 CPU, 2GB RAM | 2 CPU, 4GB RAM |

## Local Development

### Quick Start

```bash
# Clone repository
git clone https://github.com/example/federated-learning-platform.git
cd federated-learning-platform

# Run setup script
./scripts/setup.sh

# Start services
make docker-up

# Verify services are running
make health-check
```

### Manual Setup

```bash
# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -e ".[dev]"

# Copy environment file
cp .env.example .env
# Edit .env with your settings

# Start database and cache
docker-compose -f infra/docker/docker-compose.yml up -d postgres redis

# Run migrations
cd services/coordinator && alembic upgrade head && cd ../..

# Start coordinator
make run-coordinator

# In another terminal, start aggregator
make run-aggregator
```

## Docker Deployment

### Build Images

```bash
# Build all images
make docker-build

# Or build individually
docker build -f infra/docker/Dockerfile.coordinator -t fl-coordinator:latest .
docker build -f infra/docker/Dockerfile.aggregator -t fl-aggregator:latest .
docker build -f infra/docker/Dockerfile.client-agent -t fl-client-agent:latest .
```

### Run with Docker Compose

```bash
# Start all services
docker-compose -f infra/docker/docker-compose.yml up -d

# View logs
docker-compose -f infra/docker/docker-compose.yml logs -f

# Stop services
docker-compose -f infra/docker/docker-compose.yml down
```

### Environment Variables

Create a `.env` file with:

```bash
# Required
DATABASE_URL=postgresql://user:pass@postgres:5432/fl_db
REDIS_URL=redis://redis:6379/0
JWT_SECRET_KEY=your-secret-key

# Optional
ENVIRONMENT=production
LOG_LEVEL=INFO
```

## Kubernetes Deployment

### Prerequisites

```bash
# Ensure kubectl is configured
kubectl cluster-info

# Add Helm repositories
helm repo add bitnami https://charts.bitnami.com/bitnami
helm repo update
```

### Deploy with Helm

```bash
# Create namespace
kubectl create namespace fl-platform

# Create secrets
kubectl create secret generic fl-secrets \
  --from-literal=jwt-secret-key=$(openssl rand -hex 32) \
  --from-literal=db-password=$(openssl rand -hex 16) \
  -n fl-platform

# Install the chart
helm install fl-platform ./infra/helm/fl-platform \
  --namespace fl-platform \
  --values ./infra/helm/fl-platform/values.yaml

# Verify deployment
kubectl get pods -n fl-platform
```

### Custom Values

Create a custom values file:

```yaml
# values-production.yaml
coordinator:
  replicas: 3
  resources:
    requests:
      cpu: 500m
      memory: 512Mi
    limits:
      cpu: 2000m
      memory: 2Gi

aggregator:
  replicas: 2
  resources:
    requests:
      cpu: 1000m
      memory: 1Gi

postgresql:
  primary:
    persistence:
      size: 100Gi

ingress:
  enabled: true
  hostname: fl-platform.example.com
  tls: true
```

Deploy with custom values:

```bash
helm upgrade --install fl-platform ./infra/helm/fl-platform \
  --namespace fl-platform \
  --values ./infra/helm/fl-platform/values-production.yaml
```

## AWS Production Deployment

### Infrastructure with Terraform

```bash
cd infra/terraform

# Initialize Terraform
terraform init

# Create workspace
terraform workspace new production

# Plan deployment
terraform plan -var-file=production.tfvars -out=tfplan

# Apply
terraform apply tfplan
```

### Terraform Variables

Create `production.tfvars`:

```hcl
environment = "production"
aws_region  = "us-east-1"

# EKS Configuration
eks_cluster_name   = "fl-platform-prod"
eks_node_min_size  = 3
eks_node_max_size  = 10
eks_instance_types = ["t3.large", "t3.xlarge"]

# RDS Configuration
rds_instance_class    = "db.r5.large"
rds_allocated_storage = 100
rds_multi_az          = true

# ElastiCache Configuration
redis_node_type       = "cache.r5.large"
redis_num_cache_nodes = 2
```

### Post-Deployment

```bash
# Update kubeconfig
aws eks update-kubeconfig --name fl-platform-prod --region us-east-1

# Deploy application
helm upgrade --install fl-platform ./infra/helm/fl-platform \
  --namespace fl-platform \
  --values ./infra/helm/fl-platform/values-production.yaml

# Verify
kubectl get pods -n fl-platform
kubectl get ingress -n fl-platform
```

## Configuration

### Environment Configuration

| Variable | Description | Default |
|----------|-------------|---------|
| `ENVIRONMENT` | Environment name | development |
| `DATABASE_URL` | PostgreSQL connection string | required |
| `REDIS_URL` | Redis connection string | required |
| `JWT_SECRET_KEY` | JWT signing key | required |
| `COORDINATOR_PORT` | Coordinator API port | 8000 |
| `AGGREGATOR_PORT` | Aggregator API port | 8001 |
| `LOG_LEVEL` | Logging level | INFO |

### Security Configuration

```bash
# Generate JWT secret
openssl rand -hex 32

# Generate API key
python -c "import secrets; print(f'fl_{secrets.token_urlsafe(32)}')"
```

## Monitoring Setup

### Prometheus & Grafana

```bash
# Deploy monitoring stack
helm install prometheus bitnami/kube-prometheus \
  --namespace monitoring \
  --create-namespace

# Import FL Platform dashboard
kubectl apply -f monitoring/grafana/dashboards/
```

### Accessing Dashboards

```bash
# Port-forward Grafana
kubectl port-forward svc/prometheus-grafana 3000:80 -n monitoring

# Access at http://localhost:3000
# Default credentials: admin / admin
```

## Troubleshooting

### Common Issues

#### Database Connection Failed

```bash
# Check database is running
kubectl get pods -l app=postgresql -n fl-platform

# Check logs
kubectl logs -l app=postgresql -n fl-platform

# Test connection
kubectl run pg-test --rm -it --image=postgres:15 -- \
  psql -h fl-platform-postgresql -U fl_user -d fl_db
```

#### Pods Not Starting

```bash
# Check pod status
kubectl describe pod <pod-name> -n fl-platform

# Check events
kubectl get events -n fl-platform --sort-by='.lastTimestamp'
```

#### Memory Issues

```bash
# Check resource usage
kubectl top pods -n fl-platform

# Increase limits in values.yaml
coordinator:
  resources:
    limits:
      memory: 4Gi
```

### Health Checks

```bash
# API health
curl http://localhost:8000/health

# Database health
curl http://localhost:8000/health/ready

# Full system check
./scripts/health_check.sh
```

### Logs

```bash
# View coordinator logs
kubectl logs -f -l app=coordinator -n fl-platform

# View aggregator logs
kubectl logs -f -l app=aggregator -n fl-platform

# Export logs
kubectl logs -l app=coordinator -n fl-platform > coordinator.log
```
