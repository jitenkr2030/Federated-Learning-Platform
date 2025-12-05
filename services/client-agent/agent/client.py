"""
FL Client - Communication with Coordinator and Aggregator
"""
import httpx
import asyncio
import base64
import json
import logging
from typing import Optional, Dict, Any, Tuple
from datetime import datetime
import hashlib

from .crypto import CryptoManager

logger = logging.getLogger("fl-client")


class FLClient:
    """
    Federated Learning Client
    
    Handles all communication with the FL platform:
    - Registration and authentication
    - Round polling and participation
    - Model fetching and update submission
    - Encryption of model updates
    """
    
    def __init__(
        self,
        client_id: str,
        coordinator_url: str,
        aggregator_url: str,
        api_key: str,
        timeout: int = 60
    ):
        self.client_id = client_id
        self.coordinator_url = coordinator_url.rstrip('/')
        self.aggregator_url = aggregator_url.rstrip('/')
        self.api_key = api_key
        self.timeout = timeout
        
        # Initialize crypto manager
        self.crypto = CryptoManager()
        
        # HTTP client
        self.http_client = httpx.AsyncClient(
            timeout=timeout,
            headers={
                "X-API-Key": api_key,
                "X-Client-ID": client_id,
                "Content-Type": "application/json"
            }
        )
        
        self.registered = False
        self.current_round_id: Optional[str] = None
        
    async def register_or_checkin(self) -> bool:
        """Register client or check in if already registered"""
        try:
            response = await self.http_client.post(
                f"{self.coordinator_url}/api/v1/clients/{self.client_id}/heartbeat",
                json={
                    "status": "active",
                    "hardware_metrics": self._get_hardware_metrics()
                }
            )
            
            if response.status_code == 404:
                # Client not found, needs registration
                # In production, registration would be a separate flow
                logger.warning("Client not registered. Contact admin for registration.")
                return False
            
            response.raise_for_status()
            self.registered = True
            logger.info("Client check-in successful")
            return True
            
        except Exception as e:
            logger.error(f"Registration/check-in failed: {e}")
            return False
    
    async def poll_for_round(self) -> Optional[Dict[str, Any]]:
        """Poll coordinator for available training rounds"""
        try:
            response = await self.http_client.get(
                f"{self.coordinator_url}/api/v1/clients/{self.client_id}/next-round"
            )
            
            if response.status_code == 204:
                # No round available
                return None
            
            if response.status_code == 200:
                round_info = response.json()
                self.current_round_id = round_info.get('round_id')
                return round_info
            
            response.raise_for_status()
            
        except httpx.HTTPStatusError as e:
            if e.response.status_code != 404:
                logger.error(f"Error polling for round: {e}")
        except Exception as e:
            logger.error(f"Error polling for round: {e}")
        
        return None
    
    async def fetch_model(self, model_id: str) -> bytes:
        """Fetch the current global model"""
        try:
            response = await self.http_client.get(
                f"{self.coordinator_url}/api/v1/models/{model_id}/artifact"
            )
            response.raise_for_status()
            
            # Verify model hash if provided
            expected_hash = response.headers.get('X-Model-Hash')
            model_data = response.content
            
            if expected_hash:
                actual_hash = hashlib.sha256(model_data).hexdigest()
                if actual_hash != expected_hash:
                    raise ValueError("Model hash mismatch")
            
            logger.info(f"Fetched model {model_id}: {len(model_data)} bytes")
            return model_data
            
        except Exception as e:
            logger.error(f"Error fetching model: {e}")
            raise
    
    async def encrypt_update(self, update: bytes) -> str:
        """Encrypt model update for secure transmission"""
        # Get aggregator's public key
        agg_public_key = await self._get_aggregator_public_key()
        
        # Encrypt update
        encrypted = self.crypto.encrypt_update(update, agg_public_key)
        
        return base64.b64encode(encrypted).decode('utf-8')
    
    async def submit_update(
        self,
        round_id: str,
        update: str,
        num_samples: int,
        local_metrics: Dict[str, Any]
    ) -> bool:
        """Submit encrypted model update to aggregator"""
        try:
            # Generate attestation
            attestation = self.crypto.generate_attestation(
                round_id=round_id,
                update_hash=hashlib.sha256(update.encode()).hexdigest()
            )
            
            response = await self.http_client.post(
                f"{self.aggregator_url}/v1/submit-update",
                json={
                    "client_id": self.client_id,
                    "round_id": round_id,
                    "update_data": update,
                    "num_samples": num_samples,
                    "attestation": attestation,
                    "signature": self.crypto.sign(update)
                }
            )
            response.raise_for_status()
            
            logger.info(f"Update submitted for round {round_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error submitting update: {e}")
            raise
    
    async def report_failure(self, round_id: str, error: str):
        """Report training failure to coordinator"""
        try:
            await self.http_client.post(
                f"{self.coordinator_url}/api/v1/rounds/{round_id}/client-failure",
                json={
                    "client_id": self.client_id,
                    "error": error,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
        except Exception as e:
            logger.error(f"Error reporting failure: {e}")
    
    async def disconnect(self):
        """Disconnect and cleanup"""
        try:
            await self.http_client.post(
                f"{self.coordinator_url}/api/v1/clients/{self.client_id}/disconnect"
            )
        except:
            pass
        finally:
            await self.http_client.aclose()
            logger.info("Client disconnected")
    
    async def _get_aggregator_public_key(self) -> bytes:
        """Fetch aggregator's public key for encryption"""
        try:
            response = await self.http_client.get(
                f"{self.aggregator_url}/v1/public-key"
            )
            if response.status_code == 200:
                return base64.b64decode(response.json()['public_key'])
        except:
            pass
        
        # Fallback to stored key
        return self.crypto.get_aggregator_public_key()
    
    def _get_hardware_metrics(self) -> Dict[str, Any]:
        """Collect hardware metrics for telemetry"""
        import platform
        
        metrics = {
            "platform": platform.system(),
            "processor": platform.processor(),
            "python_version": platform.python_version()
        }
        
        # Try to get more detailed metrics
        try:
            import psutil
            metrics.update({
                "cpu_count": psutil.cpu_count(),
                "memory_total_gb": round(psutil.virtual_memory().total / (1024**3), 2),
                "memory_available_gb": round(psutil.virtual_memory().available / (1024**3), 2)
            })
        except ImportError:
            pass
        
        # Check for GPU
        try:
            import torch
            if torch.cuda.is_available():
                metrics["gpu"] = {
                    "available": True,
                    "device_count": torch.cuda.device_count(),
                    "device_name": torch.cuda.get_device_name(0)
                }
        except ImportError:
            pass
        
        return metrics
