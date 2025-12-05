#!/bin/bash
# =============================================================================
# Federated Learning Platform - Database Backup Script
# =============================================================================
# Creates backups of the PostgreSQL database
# =============================================================================

set -e

# Configuration
BACKUP_DIR="${BACKUP_DIR:-./backups}"
POSTGRES_HOST="${POSTGRES_HOST:-localhost}"
POSTGRES_PORT="${POSTGRES_PORT:-5432}"
POSTGRES_DB="${POSTGRES_DB:-federated_learning}"
POSTGRES_USER="${POSTGRES_USER:-fl_user}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

info() { echo -e "${BLUE}[INFO]${NC} $1"; }
success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }

# Create backup directory
mkdir -p "$BACKUP_DIR"

# Generate backup filename
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="${BACKUP_DIR}/fl_platform_${TIMESTAMP}.sql.gz"

info "Starting database backup..."
info "Host: ${POSTGRES_HOST}:${POSTGRES_PORT}"
info "Database: ${POSTGRES_DB}"

# Create backup
PGPASSWORD="$POSTGRES_PASSWORD" pg_dump \
    -h "$POSTGRES_HOST" \
    -p "$POSTGRES_PORT" \
    -U "$POSTGRES_USER" \
    -d "$POSTGRES_DB" \
    --format=plain \
    --no-owner \
    --no-privileges \
    | gzip > "$BACKUP_FILE"

# Get backup size
BACKUP_SIZE=$(du -h "$BACKUP_FILE" | cut -f1)

success "Backup created: $BACKUP_FILE ($BACKUP_SIZE)"

# Clean up old backups
info "Cleaning up backups older than $RETENTION_DAYS days..."
find "$BACKUP_DIR" -name "fl_platform_*.sql.gz" -mtime +$RETENTION_DAYS -delete

# List recent backups
echo ""
echo "Recent backups:"
ls -lh "$BACKUP_DIR"/fl_platform_*.sql.gz 2>/dev/null | tail -5

echo ""
success "Backup complete!"
