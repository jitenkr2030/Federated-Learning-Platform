"""
Example: Bank FL Client

This example demonstrates how a bank would set up an FL client
for collaborative fraud detection model training.

Use Case:
- Multiple banks collaborate to train a fraud detection model
- Each bank's transaction data stays on their premises
- Only encrypted model updates are shared
- Consortium learns from diverse fraud patterns
"""
import asyncio
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("bank-client")


class BankFLClient:
    """
    Bank-specific FL Client for fraud detection
    
    Features:
    - Trains on transaction data locally
    - Applies strict differential privacy
    - Supports regulatory compliance logging
    """
    
    def __init__(self, bank_id: str, config: Dict[str, Any]):
        self.bank_id = bank_id
        self.config = config
        
        # Compliance tracking
        self.training_logs = []
        self.privacy_budget_spent = 0.0
    
    def get_default_config(self) -> Dict[str, Any]:
        """Default configuration for bank FL client"""
        return {
            "client_id": f"bank_{self.bank_id}",
            "organization": f"Bank {self.bank_id}",
            
            # Model for fraud detection
            "model_config": {
                "architecture": "fraud_detector_v2",
                "input_features": 30,  # Transaction features
                "hidden_layers": [256, 128, 64],
                "output_classes": 2  # Fraud / Not Fraud
            },
            
            # Privacy settings (financial regulations)
            "dp_config": {
                "enabled": True,
                "noise_multiplier": 1.2,
                "max_grad_norm": 1.0,
                "delta": 1e-5,
                "target_epsilon": 8.0  # Total privacy budget
            },
            
            # Compliance
            "audit_logging": True,
            "data_retention_days": 90
        }
    
    async def load_transaction_data(self):
        """
        Load transaction data from bank's data warehouse
        
        Features typically include:
        - Transaction amount
        - Merchant category
        - Geographic location
        - Time patterns
        - Card presence indicators
        - Historical behavior features
        """
        logger.info("Loading transaction data from data warehouse")
        
        # In production:
        # - Connect to data warehouse (Snowflake, BigQuery, etc.)
        # - Load recent transactions
        # - Feature engineering pipeline
        # - Create balanced dataset (fraud cases are rare)
        
        # Simulated data stats
        data_stats = {
            "total_transactions": 1_000_000,
            "fraud_cases": 1_200,
            "fraud_rate": 0.0012,
            "date_range": "2024-01-01 to 2024-01-31"
        }
        
        logger.info(f"Loaded data: {data_stats}")
        
        return None  # Placeholder for DataLoader
    
    async def train_round(self, global_model: bytes, round_config: dict):
        """
        Perform local training for fraud detection
        
        Key considerations:
        - Handle class imbalance (rare fraud events)
        - Apply DP to protect transaction patterns
        - Track privacy budget consumption
        """
        round_id = round_config.get("round_id", "unknown")
        logger.info(f"Starting training round {round_id}")
        
        start_time = datetime.utcnow()
        
        # Load data
        train_loader = await self.load_transaction_data()
        
        # Train with DP-SGD
        # In production: use Opacus or TF Privacy
        
        # Simulated training metrics
        metrics = {
            "num_samples": 100_000,
            "num_fraud_samples": 1_200,
            "local_loss": 0.15,
            "local_auc": 0.94,
            "local_precision": 0.85,
            "local_recall": 0.78,
            "training_time_seconds": 120
        }
        
        # Privacy accounting
        epsilon_this_round = 0.5  # Example epsilon spent
        self.privacy_budget_spent += epsilon_this_round
        metrics["epsilon_spent"] = epsilon_this_round
        metrics["total_epsilon_spent"] = self.privacy_budget_spent
        
        # Compliance logging
        self.log_training_event(round_id, metrics)
        
        elapsed = (datetime.utcnow() - start_time).total_seconds()
        logger.info(f"Training complete in {elapsed:.2f}s: AUC={metrics['local_auc']}")
        
        return b"encrypted_model_update", metrics
    
    def log_training_event(self, round_id: str, metrics: dict):
        """Log training event for compliance/audit"""
        event = {
            "timestamp": datetime.utcnow().isoformat(),
            "bank_id": self.bank_id,
            "round_id": round_id,
            "metrics": metrics,
            "privacy_budget_remaining": (
                self.config.get("dp_config", {}).get("target_epsilon", 10.0) -
                self.privacy_budget_spent
            )
        }
        
        self.training_logs.append(event)
        
        # In production, send to audit logging system
        logger.debug(f"Audit log: {event}")
    
    def check_privacy_budget(self) -> bool:
        """Check if privacy budget is exhausted"""
        target = self.config.get("dp_config", {}).get("target_epsilon", 10.0)
        remaining = target - self.privacy_budget_spent
        
        if remaining <= 0:
            logger.warning("Privacy budget exhausted!")
            return False
        
        logger.info(f"Privacy budget remaining: {remaining:.2f}")
        return True
    
    async def run(self):
        """Main client loop"""
        logger.info(f"Starting Bank FL Client: {self.bank_id}")
        
        while self.check_privacy_budget():
            # Poll for rounds
            await asyncio.sleep(60)
            logger.info("Polling for training rounds...")


def main():
    """Entry point for bank client"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Bank FL Client for Fraud Detection")
    parser.add_argument("--bank-id", required=True, help="Bank identifier")
    parser.add_argument("--config", help="Path to configuration file")
    parser.add_argument("--api-key", required=True, help="API key")
    
    args = parser.parse_args()
    
    client = BankFLClient(bank_id=args.bank_id, config={})
    asyncio.run(client.run())


if __name__ == "__main__":
    main()
