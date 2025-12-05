"""
Heartbeat Service for FL Client Agent

Sends periodic heartbeats to coordinator to:
- Indicate client availability
- Report hardware metrics
- Receive configuration updates
"""
import asyncio
import logging
from datetime import datetime
from typing import Optional, Dict, Any

logger = logging.getLogger("fl-client.heartbeat")


class HeartbeatService:
    """
    Background service that sends periodic heartbeats
    
    Features:
    - Configurable interval
    - Hardware metrics collection
    - Automatic retry on failure
    - Graceful degradation
    """
    
    def __init__(
        self,
        client,  # FLClient instance
        interval_seconds: int = 60,
        max_failures: int = 5
    ):
        self.client = client
        self.interval = interval_seconds
        self.max_failures = max_failures
        
        self.running = False
        self.consecutive_failures = 0
        self.last_success: Optional[datetime] = None
    
    async def start(self):
        """Start the heartbeat service"""
        self.running = True
        logger.info(f"Starting heartbeat service (interval: {self.interval}s)")
        
        while self.running:
            try:
                await self._send_heartbeat()
                self.consecutive_failures = 0
                self.last_success = datetime.utcnow()
                
            except Exception as e:
                self.consecutive_failures += 1
                logger.warning(
                    f"Heartbeat failed ({self.consecutive_failures}/{self.max_failures}): {e}"
                )
                
                if self.consecutive_failures >= self.max_failures:
                    logger.error("Max heartbeat failures reached")
                    # Could trigger reconnection logic here
            
            await asyncio.sleep(self.interval)
    
    async def stop(self):
        """Stop the heartbeat service"""
        self.running = False
        logger.info("Heartbeat service stopped")
    
    async def _send_heartbeat(self):
        """Send a single heartbeat"""
        metrics = self._collect_metrics()
        
        response = await self.client.http_client.post(
            f"{self.client.coordinator_url}/api/v1/clients/{self.client.client_id}/heartbeat",
            json={
                "status": "active",
                "hardware_metrics": metrics
            }
        )
        response.raise_for_status()
        
        # Process any commands from coordinator
        data = response.json()
        if "next_heartbeat_seconds" in data:
            self.interval = data["next_heartbeat_seconds"]
        
        return data
    
    def _collect_metrics(self) -> Dict[str, Any]:
        """Collect hardware metrics"""
        metrics = {
            "timestamp": datetime.utcnow().isoformat(),
            "uptime_seconds": self._get_uptime()
        }
        
        try:
            import psutil
            
            # CPU
            metrics["cpu_percent"] = psutil.cpu_percent(interval=1)
            metrics["cpu_count"] = psutil.cpu_count()
            
            # Memory
            mem = psutil.virtual_memory()
            metrics["memory_total_gb"] = round(mem.total / (1024**3), 2)
            metrics["memory_used_gb"] = round(mem.used / (1024**3), 2)
            metrics["memory_percent"] = mem.percent
            
            # Disk
            disk = psutil.disk_usage('/')
            metrics["disk_total_gb"] = round(disk.total / (1024**3), 2)
            metrics["disk_used_gb"] = round(disk.used / (1024**3), 2)
            metrics["disk_percent"] = round(disk.percent, 1)
            
        except ImportError:
            pass
        
        # GPU metrics
        try:
            import torch
            if torch.cuda.is_available():
                metrics["gpu_available"] = True
                metrics["gpu_count"] = torch.cuda.device_count()
                metrics["gpu_name"] = torch.cuda.get_device_name(0)
                
                # GPU memory
                metrics["gpu_memory_total_gb"] = round(
                    torch.cuda.get_device_properties(0).total_memory / (1024**3), 2
                )
                metrics["gpu_memory_allocated_gb"] = round(
                    torch.cuda.memory_allocated(0) / (1024**3), 2
                )
        except ImportError:
            metrics["gpu_available"] = False
        
        return metrics
    
    def _get_uptime(self) -> float:
        """Get process uptime in seconds"""
        try:
            import psutil
            import os
            
            process = psutil.Process(os.getpid())
            return (datetime.now() - datetime.fromtimestamp(process.create_time())).total_seconds()
        except:
            return 0.0
    
    @property
    def is_healthy(self) -> bool:
        """Check if heartbeat service is healthy"""
        if not self.running:
            return False
        if self.consecutive_failures >= self.max_failures:
            return False
        return True
    
    def get_status(self) -> Dict[str, Any]:
        """Get service status"""
        return {
            "running": self.running,
            "healthy": self.is_healthy,
            "consecutive_failures": self.consecutive_failures,
            "last_success": self.last_success.isoformat() if self.last_success else None,
            "interval_seconds": self.interval
        }
