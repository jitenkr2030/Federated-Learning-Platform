"""
Database models for FL Platform
"""
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, DateTime, JSON, 
    ForeignKey, Text, Enum, Index, LargeBinary
)
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
from datetime import datetime
import uuid
import enum

from .database import Base


class RoundStatus(str, enum.Enum):
    """FL Round status"""
    PENDING = "pending"
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    AGGREGATING = "aggregating"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ClientStatus(str, enum.Enum):
    """FL Client status"""
    REGISTERED = "registered"
    ACTIVE = "active"
    TRAINING = "training"
    INACTIVE = "inactive"
    REVOKED = "revoked"


class ModelStatus(str, enum.Enum):
    """Model status"""
    DRAFT = "draft"
    TRAINING = "training"
    VALIDATING = "validating"
    APPROVED = "approved"
    DEPLOYED = "deployed"
    DEPRECATED = "deprecated"
    ROLLED_BACK = "rolled_back"


class FLConsortium(Base):
    """Consortium - group of organizations participating in FL"""
    __tablename__ = "consortiums"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), unique=True, nullable=False)
    description = Column(Text)
    settings = Column(JSONB, default={})
    
    # Privacy settings
    dp_enabled = Column(Boolean, default=True)
    dp_epsilon = Column(Float, default=1.0)
    dp_delta = Column(Float, default=1e-5)
    secure_agg_type = Column(String(50), default="mpc")  # mpc, tee
    
    # Billing
    billing_tier = Column(String(50), default="standard")
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    clients = relationship("FLClient", back_populates="consortium")
    models = relationship("FLModel", back_populates="consortium")
    rounds = relationship("FLRound", back_populates="consortium")


class FLClient(Base):
    """FL Client - an organization's agent that performs local training"""
    __tablename__ = "clients"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    client_id = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    organization = Column(String(255))
    
    consortium_id = Column(UUID(as_uuid=True), ForeignKey("consortiums.id"), nullable=False)
    
    status = Column(Enum(ClientStatus), default=ClientStatus.REGISTERED)
    
    # Authentication
    api_key_hash = Column(String(255))
    public_key = Column(Text)  # For secure aggregation
    
    # Capabilities
    capabilities = Column(JSONB, default={})
    hardware_info = Column(JSONB, default={})
    
    # Stats
    total_rounds_participated = Column(Integer, default=0)
    total_samples_contributed = Column(Integer, default=0)
    last_seen_at = Column(DateTime)
    
    # Attestation
    attestation_type = Column(String(50))  # sgx, nitro, none
    attestation_data = Column(JSONB)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    consortium = relationship("FLConsortium", back_populates="clients")
    round_participations = relationship("RoundParticipation", back_populates="client")
    
    __table_args__ = (
        Index("idx_client_consortium_status", consortium_id, status),
    )


class FLModel(Base):
    """FL Model - the model being trained"""
    __tablename__ = "models"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    version = Column(String(50), nullable=False)
    
    consortium_id = Column(UUID(as_uuid=True), ForeignKey("consortiums.id"), nullable=False)
    
    status = Column(Enum(ModelStatus), default=ModelStatus.DRAFT)
    
    # Model metadata
    framework = Column(String(50))  # pytorch, tensorflow, onnx
    architecture = Column(JSONB)
    hyperparameters = Column(JSONB, default={})
    
    # Storage
    artifact_path = Column(String(500))
    artifact_hash = Column(String(64))
    artifact_signature = Column(Text)
    
    # Metrics
    metrics = Column(JSONB, default={})
    validation_results = Column(JSONB)
    
    # Privacy
    dp_epsilon_spent = Column(Float, default=0.0)
    total_rounds = Column(Integer, default=0)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    consortium = relationship("FLConsortium", back_populates="models")
    rounds = relationship("FLRound", back_populates="model")
    
    __table_args__ = (
        Index("idx_model_consortium_version", consortium_id, version),
    )


class FLRound(Base):
    """FL Training Round"""
    __tablename__ = "rounds"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    round_number = Column(Integer, nullable=False)
    
    consortium_id = Column(UUID(as_uuid=True), ForeignKey("consortiums.id"), nullable=False)
    model_id = Column(UUID(as_uuid=True), ForeignKey("models.id"), nullable=False)
    
    status = Column(Enum(RoundStatus), default=RoundStatus.PENDING)
    
    # Configuration
    config = Column(JSONB, default={})
    min_clients = Column(Integer, default=2)
    max_clients = Column(Integer)
    target_clients = Column(JSONB, default=[])  # List of client IDs or selectors
    
    # Training params
    num_local_epochs = Column(Integer, default=1)
    batch_size = Column(Integer, default=32)
    learning_rate = Column(Float, default=0.01)
    
    # Privacy
    dp_noise_multiplier = Column(Float)
    
    # Timing
    scheduled_at = Column(DateTime)
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    timeout_seconds = Column(Integer, default=3600)
    
    # Results
    participating_clients = Column(Integer, default=0)
    total_samples = Column(Integer, default=0)
    aggregated_metrics = Column(JSONB)
    
    # Error handling
    error_message = Column(Text)
    retry_count = Column(Integer, default=0)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    consortium = relationship("FLConsortium", back_populates="rounds")
    model = relationship("FLModel", back_populates="rounds")
    participations = relationship("RoundParticipation", back_populates="round")
    
    __table_args__ = (
        Index("idx_round_model_status", model_id, status),
        Index("idx_round_consortium_number", consortium_id, round_number),
    )


class RoundParticipation(Base):
    """Client participation in a round"""
    __tablename__ = "round_participations"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    round_id = Column(UUID(as_uuid=True), ForeignKey("rounds.id"), nullable=False)
    client_id = Column(UUID(as_uuid=True), ForeignKey("clients.id"), nullable=False)
    
    # Status
    status = Column(String(50), default="invited")  # invited, accepted, training, submitted, failed
    
    # Contribution
    num_samples = Column(Integer)
    training_time_seconds = Column(Float)
    
    # Update info
    update_hash = Column(String(64))
    update_size_bytes = Column(Integer)
    
    # Metrics
    local_metrics = Column(JSONB)
    
    # Timing
    invited_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime)
    submitted_at = Column(DateTime)
    
    # Relationships
    round = relationship("FLRound", back_populates="participations")
    client = relationship("FLClient", back_populates="round_participations")
    
    __table_args__ = (
        Index("idx_participation_round_client", round_id, client_id, unique=True),
    )


class AuditLog(Base):
    """Immutable audit log for compliance"""
    __tablename__ = "audit_logs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Event info
    event_type = Column(String(100), nullable=False)
    event_action = Column(String(100), nullable=False)
    
    # Actor
    actor_type = Column(String(50))  # user, client, system
    actor_id = Column(String(100))
    
    # Resource
    resource_type = Column(String(100))
    resource_id = Column(String(100))
    
    # Details
    details = Column(JSONB)
    ip_address = Column(String(45))
    user_agent = Column(String(500))
    
    # Integrity
    previous_hash = Column(String(64))
    event_hash = Column(String(64))
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index("idx_audit_event_type", event_type, created_at),
        Index("idx_audit_actor", actor_type, actor_id, created_at),
        Index("idx_audit_resource", resource_type, resource_id, created_at),
    )


class DPPrivacyLedger(Base):
    """Privacy budget tracking for differential privacy"""
    __tablename__ = "dp_privacy_ledger"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    consortium_id = Column(UUID(as_uuid=True), ForeignKey("consortiums.id"), nullable=False)
    model_id = Column(UUID(as_uuid=True), ForeignKey("models.id"), nullable=False)
    client_id = Column(UUID(as_uuid=True), ForeignKey("clients.id"))
    round_id = Column(UUID(as_uuid=True), ForeignKey("rounds.id"))
    
    # Privacy accounting
    epsilon_spent = Column(Float, nullable=False)
    delta_spent = Column(Float, nullable=False)
    noise_multiplier = Column(Float)
    max_grad_norm = Column(Float)
    
    # Cumulative
    cumulative_epsilon = Column(Float, nullable=False)
    cumulative_delta = Column(Float, nullable=False)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index("idx_dp_ledger_model", model_id, created_at),
    )
