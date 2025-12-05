"""Initial database schema for Federated Learning Platform.

Revision ID: 20241203_000001
Revises:
Create Date: 2024-12-03 00:00:01

This migration creates all initial tables for the federated learning platform:
- consortia: Organizations/groups participating in federated learning
- users: Platform users with role-based access
- clients: FL client registrations
- models: Machine learning model definitions
- model_versions: Versioned model artifacts
- rounds: Federated learning training rounds
- client_round_participation: Client participation in rounds
- audit_logs: Security and compliance audit trail
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# Revision identifiers
revision: str = "20241203_000001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create all initial database tables."""

    # =========================================================================
    # Consortia Table
    # =========================================================================
    op.create_table(
        "consortia",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False, unique=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("industry", sa.String(100), nullable=True),
        sa.Column(
            "status",
            sa.Enum("active", "inactive", "suspended", name="consortium_status"),
            nullable=False,
            default="active",
        ),
        sa.Column("config", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), onupdate=sa.func.now()),
    )
    op.create_index("ix_consortia_name", "consortia", ["name"])
    op.create_index("ix_consortia_status", "consortia", ["status"])

    # =========================================================================
    # Users Table
    # =========================================================================
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=True),
        sa.Column(
            "role",
            sa.Enum("admin", "consortium_owner", "data_provider", "viewer", name="user_role"),
            nullable=False,
            default="viewer",
        ),
        sa.Column(
            "consortium_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("consortia.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("is_verified", sa.Boolean, default=False),
        sa.Column("last_login", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), onupdate=sa.func.now()),
    )
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_role", "users", ["role"])
    op.create_index("ix_users_consortium_id", "users", ["consortium_id"])

    # =========================================================================
    # Clients Table
    # =========================================================================
    op.create_table(
        "clients",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("client_id", sa.String(100), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column(
            "consortium_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("consortia.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum("registered", "active", "training", "inactive", "revoked", name="client_status"),
            nullable=False,
            default="registered",
        ),
        sa.Column("public_key", sa.Text, nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("capabilities", postgresql.JSONB, nullable=True),
        sa.Column("last_heartbeat", sa.DateTime(timezone=True), nullable=True),
        sa.Column("data_samples_count", sa.BigInteger, default=0),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), onupdate=sa.func.now()),
    )
    op.create_index("ix_clients_client_id", "clients", ["client_id"])
    op.create_index("ix_clients_consortium_id", "clients", ["consortium_id"])
    op.create_index("ix_clients_status", "clients", ["status"])

    # =========================================================================
    # Models Table
    # =========================================================================
    op.create_table(
        "models",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column(
            "consortium_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("consortia.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("framework", sa.String(50), nullable=False, default="pytorch"),
        sa.Column("architecture", postgresql.JSONB, nullable=True),
        sa.Column("hyperparameters", postgresql.JSONB, nullable=True),
        sa.Column(
            "status",
            sa.Enum("draft", "active", "archived", "deprecated", name="model_status"),
            nullable=False,
            default="draft",
        ),
        sa.Column("current_version", sa.Integer, default=0),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), onupdate=sa.func.now()),
        sa.UniqueConstraint("name", "consortium_id", name="uq_model_name_consortium"),
    )
    op.create_index("ix_models_consortium_id", "models", ["consortium_id"])
    op.create_index("ix_models_status", "models", ["status"])

    # =========================================================================
    # Model Versions Table
    # =========================================================================
    op.create_table(
        "model_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "model_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("models.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("storage_path", sa.String(500), nullable=False),
        sa.Column("file_hash", sa.String(64), nullable=True),
        sa.Column("file_size_bytes", sa.BigInteger, nullable=True),
        sa.Column("metrics", postgresql.JSONB, nullable=True),
        sa.Column("training_config", postgresql.JSONB, nullable=True),
        sa.Column(
            "status",
            sa.Enum("uploading", "available", "validated", "deployed", "archived", name="version_status"),
            nullable=False,
            default="uploading",
        ),
        sa.Column("round_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("model_id", "version", name="uq_model_version"),
    )
    op.create_index("ix_model_versions_model_id", "model_versions", ["model_id"])
    op.create_index("ix_model_versions_status", "model_versions", ["status"])

    # =========================================================================
    # Rounds Table
    # =========================================================================
    op.create_table(
        "rounds",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("round_number", sa.Integer, nullable=False),
        sa.Column(
            "model_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("models.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "pending", "client_selection", "training", "aggregating",
                "completed", "failed", "cancelled", name="round_status"
            ),
            nullable=False,
            default="pending",
        ),
        sa.Column("config", postgresql.JSONB, nullable=True),
        sa.Column("min_clients", sa.Integer, default=2),
        sa.Column("max_clients", sa.Integer, nullable=True),
        sa.Column("timeout_seconds", sa.Integer, default=3600),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("aggregation_method", sa.String(50), default="fedavg"),
        sa.Column("global_metrics", postgresql.JSONB, nullable=True),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("model_id", "round_number", name="uq_model_round"),
    )
    op.create_index("ix_rounds_model_id", "rounds", ["model_id"])
    op.create_index("ix_rounds_status", "rounds", ["status"])
    op.create_index("ix_rounds_round_number", "rounds", ["round_number"])

    # =========================================================================
    # Client Round Participation Table
    # =========================================================================
    op.create_table(
        "client_round_participation",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "client_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "round_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rounds.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "selected", "acknowledged", "training", "submitted",
                "aggregated", "failed", "timeout", name="participation_status"
            ),
            nullable=False,
            default="selected",
        ),
        sa.Column("samples_used", sa.Integer, nullable=True),
        sa.Column("training_time_seconds", sa.Float, nullable=True),
        sa.Column("local_metrics", postgresql.JSONB, nullable=True),
        sa.Column("update_hash", sa.String(64), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("client_id", "round_id", name="uq_client_round"),
    )
    op.create_index("ix_participation_client_id", "client_round_participation", ["client_id"])
    op.create_index("ix_participation_round_id", "client_round_participation", ["round_id"])
    op.create_index("ix_participation_status", "client_round_participation", ["status"])

    # =========================================================================
    # Audit Logs Table
    # =========================================================================
    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("client_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(50), nullable=False),
        sa.Column("resource_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.String(500), nullable=True),
        sa.Column("request_id", sa.String(100), nullable=True),
        sa.Column("details", postgresql.JSONB, nullable=True),
        sa.Column("status", sa.String(20), default="success"),
    )
    op.create_index("ix_audit_logs_timestamp", "audit_logs", ["timestamp"])
    op.create_index("ix_audit_logs_user_id", "audit_logs", ["user_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_resource_type", "audit_logs", ["resource_type"])


def downgrade() -> None:
    """Remove all database tables."""
    op.drop_table("audit_logs")
    op.drop_table("client_round_participation")
    op.drop_table("rounds")
    op.drop_table("model_versions")
    op.drop_table("models")
    op.drop_table("clients")
    op.drop_table("users")
    op.drop_table("consortia")

    # Drop enum types
    op.execute("DROP TYPE IF EXISTS participation_status")
    op.execute("DROP TYPE IF EXISTS round_status")
    op.execute("DROP TYPE IF EXISTS version_status")
    op.execute("DROP TYPE IF EXISTS model_status")
    op.execute("DROP TYPE IF EXISTS client_status")
    op.execute("DROP TYPE IF EXISTS user_role")
    op.execute("DROP TYPE IF EXISTS consortium_status")
