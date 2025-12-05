#!/bin/bash
# =============================================================================
# Federated Learning Platform - Development Setup Script
# =============================================================================
# This script sets up the development environment for the FL platform
# =============================================================================

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Print with color
info() { echo -e "${BLUE}[INFO]${NC} $1"; }
success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }
warning() { echo -e "${YELLOW}[WARNING]${NC} $1"; }
error() { echo -e "${RED}[ERROR]${NC} $1"; exit 1; }

# Check if command exists
check_command() {
    if ! command -v "$1" &> /dev/null; then
        error "$1 is required but not installed."
    fi
}

# Header
echo ""
echo "=============================================="
echo "  Federated Learning Platform Setup"
echo "=============================================="
echo ""

# Check prerequisites
info "Checking prerequisites..."
check_command python3
check_command pip
check_command docker
check_command docker-compose

# Check Python version
PYTHON_VERSION=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
REQUIRED_VERSION="3.10"
if [ "$(printf '%s\n' "$REQUIRED_VERSION" "$PYTHON_VERSION" | sort -V | head -n1)" != "$REQUIRED_VERSION" ]; then
    error "Python $REQUIRED_VERSION or higher is required. Found: $PYTHON_VERSION"
fi
success "Python $PYTHON_VERSION found"

# Create virtual environment
info "Creating virtual environment..."
if [ ! -d ".venv" ]; then
    python3 -m venv .venv
    success "Virtual environment created"
else
    warning "Virtual environment already exists"
fi

# Activate virtual environment
info "Activating virtual environment..."
source .venv/bin/activate

# Upgrade pip
info "Upgrading pip..."
pip install --upgrade pip wheel setuptools

# Install dependencies
info "Installing dependencies..."
pip install -e ".[dev]"
success "Dependencies installed"

# Install pre-commit hooks
info "Installing pre-commit hooks..."
pre-commit install
success "Pre-commit hooks installed"

# Copy environment file
info "Setting up environment file..."
if [ ! -f ".env" ]; then
    cp .env.example .env
    success "Created .env from .env.example - Please update with your settings"
else
    warning ".env already exists - skipping"
fi

# Generate secrets
info "Generating secrets..."
JWT_SECRET=$(openssl rand -hex 32)
API_SECRET=$(openssl rand -hex 32)
echo ""
echo "Generated secrets (add these to your .env file):"
echo "  JWT_SECRET_KEY=$JWT_SECRET"
echo "  API_SECRET_KEY=$API_SECRET"
echo ""

# Start Docker services
info "Starting Docker services (PostgreSQL, Redis)..."
docker-compose -f infra/docker/docker-compose.yml up -d postgres redis
sleep 5
success "Docker services started"

# Run database migrations
info "Running database migrations..."
cd services/coordinator
alembic upgrade head
cd ../..
success "Database migrations completed"

# Summary
echo ""
echo "=============================================="
echo "  Setup Complete!"
echo "=============================================="
echo ""
echo "Next steps:"
echo "  1. Update .env with your configuration"
echo "  2. Start the coordinator: make run-coordinator"
echo "  3. Start the aggregator:  make run-aggregator"
echo "  4. Run tests: make test"
echo ""
echo "For Docker-based development:"
echo "  docker-compose -f infra/docker/docker-compose.yml up -d"
echo ""
success "Happy federated learning!"
