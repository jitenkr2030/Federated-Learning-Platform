#!/bin/bash
# =============================================================================
# Federated Learning Platform - Health Check Script
# =============================================================================
# Checks the health of all platform services
# =============================================================================

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
NC='\033[0m'

# Configuration
COORDINATOR_URL="${COORDINATOR_URL:-http://localhost:8000}"
AGGREGATOR_URL="${AGGREGATOR_URL:-http://localhost:8001}"
POSTGRES_HOST="${POSTGRES_HOST:-localhost}"
POSTGRES_PORT="${POSTGRES_PORT:-5432}"
REDIS_HOST="${REDIS_HOST:-localhost}"
REDIS_PORT="${REDIS_PORT:-6379}"

# Counters
PASSED=0
FAILED=0

# Check function
check_service() {
    local name=$1
    local check_cmd=$2

    printf "Checking %-20s ... " "$name"

    if eval "$check_cmd" &>/dev/null; then
        echo -e "${GREEN}OK${NC}"
        ((PASSED++))
    else
        echo -e "${RED}FAILED${NC}"
        ((FAILED++))
    fi
}

echo ""
echo "=============================================="
echo "  FL Platform Health Check"
echo "=============================================="
echo ""

# Check Coordinator
check_service "Coordinator API" \
    "curl -sf ${COORDINATOR_URL}/health"

# Check Aggregator
check_service "Aggregator API" \
    "curl -sf ${AGGREGATOR_URL}/health"

# Check PostgreSQL
check_service "PostgreSQL" \
    "pg_isready -h ${POSTGRES_HOST} -p ${POSTGRES_PORT}"

# Check Redis
check_service "Redis" \
    "redis-cli -h ${REDIS_HOST} -p ${REDIS_PORT} ping"

# Check Docker services
if command -v docker &> /dev/null; then
    echo ""
    echo "Docker Services:"
    echo "----------------"
    docker-compose -f infra/docker/docker-compose.yml ps 2>/dev/null || echo "Docker Compose not running"
fi

# Summary
echo ""
echo "=============================================="
echo "  Results: ${GREEN}${PASSED} passed${NC}, ${RED}${FAILED} failed${NC}"
echo "=============================================="
echo ""

# Exit with error if any check failed
[ $FAILED -eq 0 ]
