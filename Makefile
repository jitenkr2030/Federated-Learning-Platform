# =============================================================================
# Federated Learning Platform - Makefile
# =============================================================================
# Common commands for development, testing, and deployment
# =============================================================================

.PHONY: help install install-dev lint format test test-unit test-integration test-e2e \
        coverage docker-build docker-up docker-down docker-logs migrate migrate-create \
        clean run-coordinator run-aggregator run-client docs deploy-staging deploy-prod

# Default target
.DEFAULT_GOAL := help

# Variables
PYTHON := python3
PIP := pip
DOCKER_COMPOSE := docker compose
PYTEST := pytest
ALEMBIC := alembic

# Colors for terminal output
BLUE := \033[0;34m
GREEN := \033[0;32m
YELLOW := \033[0;33m
RED := \033[0;31m
NC := \033[0m # No Color

# =============================================================================
# Help
# =============================================================================
help: ## Show this help message
	@echo "$(BLUE)Federated Learning Platform - Available Commands$(NC)"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-20s$(NC) %s\n", $$1, $$2}'
	@echo ""

# =============================================================================
# Installation
# =============================================================================
install: ## Install production dependencies
	@echo "$(BLUE)Installing production dependencies...$(NC)"
	$(PIP) install -e .

install-dev: ## Install development dependencies
	@echo "$(BLUE)Installing development dependencies...$(NC)"
	$(PIP) install -e ".[dev]"
	pre-commit install

install-all: ## Install all dependencies including optional ones
	@echo "$(BLUE)Installing all dependencies...$(NC)"
	$(PIP) install -e ".[dev,docs,tensorflow]"
	pre-commit install

# =============================================================================
# Code Quality
# =============================================================================
lint: ## Run linters (ruff, mypy)
	@echo "$(BLUE)Running linters...$(NC)"
	ruff check services/ tests/
	mypy services/

format: ## Format code with ruff and black
	@echo "$(BLUE)Formatting code...$(NC)"
	ruff check --fix services/ tests/
	black services/ tests/
	isort services/ tests/

check: lint ## Run all code quality checks
	@echo "$(GREEN)All checks passed!$(NC)"

# =============================================================================
# Testing
# =============================================================================
test: ## Run all tests
	@echo "$(BLUE)Running all tests...$(NC)"
	$(PYTEST) tests/ -v

test-unit: ## Run unit tests only
	@echo "$(BLUE)Running unit tests...$(NC)"
	$(PYTEST) tests/unit/ -v -m unit

test-integration: ## Run integration tests only
	@echo "$(BLUE)Running integration tests...$(NC)"
	$(PYTEST) tests/integration/ -v -m integration

test-e2e: ## Run end-to-end tests only
	@echo "$(BLUE)Running e2e tests...$(NC)"
	$(PYTEST) tests/e2e/ -v -m e2e

test-fast: ## Run tests excluding slow ones
	@echo "$(BLUE)Running fast tests...$(NC)"
	$(PYTEST) tests/ -v -m "not slow"

coverage: ## Run tests with coverage report
	@echo "$(BLUE)Running tests with coverage...$(NC)"
	$(PYTEST) tests/ --cov=services --cov-report=html --cov-report=term-missing
	@echo "$(GREEN)Coverage report generated in htmlcov/$(NC)"

# =============================================================================
# Docker Operations
# =============================================================================
docker-build: ## Build all Docker images
	@echo "$(BLUE)Building Docker images...$(NC)"
	$(DOCKER_COMPOSE) -f infra/docker/docker-compose.yml build

docker-up: ## Start all services with Docker Compose
	@echo "$(BLUE)Starting services...$(NC)"
	$(DOCKER_COMPOSE) -f infra/docker/docker-compose.yml up -d
	@echo "$(GREEN)Services started! Coordinator: http://localhost:8000$(NC)"

docker-down: ## Stop all Docker services
	@echo "$(BLUE)Stopping services...$(NC)"
	$(DOCKER_COMPOSE) -f infra/docker/docker-compose.yml down

docker-logs: ## View Docker logs
	$(DOCKER_COMPOSE) -f infra/docker/docker-compose.yml logs -f

docker-restart: docker-down docker-up ## Restart all Docker services

docker-clean: ## Remove all Docker containers, images, and volumes
	@echo "$(YELLOW)Cleaning Docker resources...$(NC)"
	$(DOCKER_COMPOSE) -f infra/docker/docker-compose.yml down -v --rmi all
	@echo "$(GREEN)Docker resources cleaned!$(NC)"

# =============================================================================
# Database Migrations
# =============================================================================
migrate: ## Run database migrations
	@echo "$(BLUE)Running database migrations...$(NC)"
	cd services/coordinator && $(ALEMBIC) upgrade head

migrate-create: ## Create a new migration (usage: make migrate-create MSG="migration message")
	@echo "$(BLUE)Creating new migration...$(NC)"
	cd services/coordinator && $(ALEMBIC) revision --autogenerate -m "$(MSG)"

migrate-rollback: ## Rollback last migration
	@echo "$(YELLOW)Rolling back last migration...$(NC)"
	cd services/coordinator && $(ALEMBIC) downgrade -1

migrate-history: ## Show migration history
	cd services/coordinator && $(ALEMBIC) history

# =============================================================================
# Local Development
# =============================================================================
run-coordinator: ## Run coordinator service locally
	@echo "$(BLUE)Starting Coordinator Service...$(NC)"
	cd services/coordinator && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

run-aggregator: ## Run aggregator service locally
	@echo "$(BLUE)Starting Aggregator Service...$(NC)"
	cd services/aggregator && uvicorn app.main:app --reload --host 0.0.0.0 --port 8001

run-client: ## Run client agent locally
	@echo "$(BLUE)Starting Client Agent...$(NC)"
	cd services/client-agent && $(PYTHON) -m agent.main

run-all: ## Run all services locally (requires multiple terminals)
	@echo "$(YELLOW)Note: Run each service in a separate terminal$(NC)"
	@echo "  Terminal 1: make run-coordinator"
	@echo "  Terminal 2: make run-aggregator"
	@echo "  Terminal 3: make run-client"

# =============================================================================
# Documentation
# =============================================================================
docs: ## Build documentation
	@echo "$(BLUE)Building documentation...$(NC)"
	mkdocs build

docs-serve: ## Serve documentation locally
	@echo "$(BLUE)Serving documentation at http://localhost:8080...$(NC)"
	mkdocs serve -a 0.0.0.0:8080

# =============================================================================
# Deployment
# =============================================================================
deploy-staging: ## Deploy to staging environment
	@echo "$(BLUE)Deploying to staging...$(NC)"
	cd infra/terraform && terraform workspace select staging || terraform workspace new staging
	cd infra/terraform && terraform apply -var-file=staging.tfvars
	helm upgrade --install fl-platform infra/helm/fl-platform -f infra/helm/fl-platform/values-staging.yaml

deploy-prod: ## Deploy to production environment
	@echo "$(RED)Deploying to production...$(NC)"
	@read -p "Are you sure you want to deploy to production? [y/N] " confirm && [ "$$confirm" = "y" ]
	cd infra/terraform && terraform workspace select production || terraform workspace new production
	cd infra/terraform && terraform apply -var-file=production.tfvars
	helm upgrade --install fl-platform infra/helm/fl-platform -f infra/helm/fl-platform/values-production.yaml

# =============================================================================
# Utilities
# =============================================================================
clean: ## Clean up generated files
	@echo "$(BLUE)Cleaning up...$(NC)"
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "htmlcov" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name ".coverage" -delete 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	@echo "$(GREEN)Cleanup complete!$(NC)"

security-scan: ## Run security vulnerability scan
	@echo "$(BLUE)Running security scan...$(NC)"
	pip-audit
	bandit -r services/ -ll

generate-secret: ## Generate a secure secret key
	@echo "$(BLUE)Generated secret key:$(NC)"
	@openssl rand -hex 32

check-deps: ## Check for outdated dependencies
	@echo "$(BLUE)Checking for outdated dependencies...$(NC)"
	pip list --outdated

# =============================================================================
# CI/CD Helpers
# =============================================================================
ci-lint: ## CI: Run linting checks
	ruff check services/ tests/ --output-format=github

ci-test: ## CI: Run tests with JUnit output
	$(PYTEST) tests/ --junitxml=test-results/junit.xml --cov=services --cov-report=xml

ci-build: ## CI: Build Docker images for CI
	$(DOCKER_COMPOSE) -f infra/docker/docker-compose.yml build --no-cache
