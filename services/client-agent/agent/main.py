"""
FL Client Agent - Main Entry Point

This agent runs on-premises at each participating organization.
It handles:
- Local training on private data
- Secure communication with coordinator
- Model update encryption and submission
- Telemetry and heartbeats
"""
import asyncio
import logging
import signal
import sys
from typing import Optional
from pathlib import Path

from .client import FLClient
from .config import ClientConfig, load_config
from .heartbeat import HeartbeatService
from .training import LocalTrainer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("fl-client-agent")


class ClientAgent:
    """
    Main FL Client Agent
    
    Orchestrates local training, communication, and telemetry
    """
    
    def __init__(self, config_path: str = None):
        self.config = load_config(config_path)
        self.client: Optional[FLClient] = None
        self.trainer: Optional[LocalTrainer] = None
        self.heartbeat: Optional[HeartbeatService] = None
        self.running = False
        
    async def initialize(self):
        """Initialize agent components"""
        logger.info("Initializing FL Client Agent...")
        
        # Initialize FL client
        self.client = FLClient(
            client_id=self.config.client_id,
            coordinator_url=self.config.coordinator_url,
            aggregator_url=self.config.aggregator_url,
            api_key=self.config.api_key
        )
        
        # Initialize trainer
        self.trainer = LocalTrainer(
            data_path=self.config.data_path,
            model_config=self.config.model_config,
            dp_config=self.config.dp_config
        )
        
        # Initialize heartbeat service
        self.heartbeat = HeartbeatService(
            client=self.client,
            interval_seconds=self.config.heartbeat_interval
        )
        
        # Perform initial registration/check-in
        await self.client.register_or_checkin()
        
        logger.info(f"Agent initialized: client_id={self.config.client_id}")
        
    async def run(self):
        """Main agent loop"""
        self.running = True
        
        # Start heartbeat
        heartbeat_task = asyncio.create_task(self.heartbeat.start())
        
        logger.info("Agent running. Waiting for training rounds...")
        
        try:
            while self.running:
                # Poll for new rounds
                round_info = await self.client.poll_for_round()
                
                if round_info:
                    await self.handle_round(round_info)
                else:
                    # No round available, wait and retry
                    await asyncio.sleep(self.config.poll_interval)
                    
        except asyncio.CancelledError:
            logger.info("Agent shutdown requested")
        finally:
            heartbeat_task.cancel()
            self.running = False
            
    async def handle_round(self, round_info: dict):
        """Handle a training round"""
        round_id = round_info['round_id']
        model_id = round_info['model_id']
        
        logger.info(f"Participating in round {round_id}")
        
        try:
            # Fetch global model
            global_model = await self.client.fetch_model(model_id)
            
            # Perform local training
            update, metrics = await self.trainer.train(
                model=global_model,
                config=round_info.get('config', {})
            )
            
            # Encrypt and submit update
            encrypted_update = await self.client.encrypt_update(update)
            
            await self.client.submit_update(
                round_id=round_id,
                update=encrypted_update,
                num_samples=metrics['num_samples'],
                local_metrics=metrics
            )
            
            logger.info(
                f"Round {round_id} complete: samples={metrics['num_samples']}, "
                f"loss={metrics.get('loss', 'N/A')}"
            )
            
        except Exception as e:
            logger.error(f"Round {round_id} failed: {e}")
            await self.client.report_failure(round_id, str(e))
            
    async def shutdown(self):
        """Graceful shutdown"""
        logger.info("Shutting down agent...")
        self.running = False
        await self.client.disconnect()


def main():
    """Entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="FL Client Agent")
    parser.add_argument(
        "--config", "-c",
        default="config.yaml",
        help="Path to configuration file"
    )
    args = parser.parse_args()
    
    agent = ClientAgent(config_path=args.config)
    
    # Handle signals
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(
            sig,
            lambda: asyncio.create_task(agent.shutdown())
        )
    
    try:
        loop.run_until_complete(agent.initialize())
        loop.run_until_complete(agent.run())
    except KeyboardInterrupt:
        pass
    finally:
        loop.run_until_complete(agent.shutdown())
        loop.close()


if __name__ == "__main__":
    main()
