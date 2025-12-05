"""
Local Training Module

Handles:
- Local model training on private data
- Differential privacy via Opacus
- Model update computation (gradients or weights)
- Compression and quantization
"""
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset
import numpy as np
from typing import Dict, Any, Tuple, Optional, List
import logging
import time
import json
import io

logger = logging.getLogger("fl-client.trainer")


class LocalTrainer:
    """
    Local training handler for FL clients
    
    Supports:
    - PyTorch models
    - Differential privacy (via Opacus)
    - Gradient compression
    - Custom training loops
    """
    
    def __init__(
        self,
        data_path: str,
        model_config: Dict[str, Any],
        dp_config: Optional[Dict[str, Any]] = None
    ):
        self.data_path = data_path
        self.model_config = model_config
        self.dp_config = dp_config or {}
        
        self.device = torch.device(
            "cuda" if torch.cuda.is_available() else "cpu"
        )
        
        self.dp_enabled = self.dp_config.get('enabled', False)
        
        logger.info(f"LocalTrainer initialized: device={self.device}, dp={self.dp_enabled}")
    
    async def train(
        self,
        model: bytes,
        config: Dict[str, Any]
    ) -> Tuple[bytes, Dict[str, Any]]:
        """
        Perform local training
        
        Args:
            model: Serialized global model
            config: Training configuration from coordinator
            
        Returns:
            Tuple of (model update bytes, training metrics)
        """
        start_time = time.time()
        
        # Load model
        net = self._load_model(model)
        net.to(self.device)
        
        # Get training parameters
        epochs = config.get('num_local_epochs', 1)
        batch_size = config.get('batch_size', 32)
        lr = config.get('learning_rate', 0.01)
        
        # Load data
        train_loader = self._load_data(batch_size)
        
        # Store initial parameters
        initial_params = self._get_model_params(net)
        
        # Setup optimizer
        optimizer = torch.optim.SGD(net.parameters(), lr=lr, momentum=0.9)
        criterion = nn.CrossEntropyLoss()
        
        # Apply differential privacy if enabled
        if self.dp_enabled:
            net, optimizer, train_loader = self._apply_dp(
                net, optimizer, train_loader
            )
        
        # Training loop
        net.train()
        total_loss = 0.0
        total_samples = 0
        
        for epoch in range(epochs):
            epoch_loss = 0.0
            epoch_samples = 0
            
            for batch_idx, (data, target) in enumerate(train_loader):
                data, target = data.to(self.device), target.to(self.device)
                
                optimizer.zero_grad()
                output = net(data)
                loss = criterion(output, target)
                loss.backward()
                
                # Gradient clipping for DP
                if self.dp_enabled:
                    self._clip_gradients(net)
                
                optimizer.step()
                
                epoch_loss += loss.item() * len(data)
                epoch_samples += len(data)
            
            total_loss += epoch_loss
            total_samples = epoch_samples  # Use last epoch samples
            
            logger.debug(
                f"Epoch {epoch+1}/{epochs}: loss={epoch_loss/epoch_samples:.4f}"
            )
        
        # Compute update (delta weights)
        final_params = self._get_model_params(net)
        update = self._compute_update(initial_params, final_params)
        
        # Apply compression if configured
        if config.get('compression', False):
            update = self._compress_update(update, config.get('compression_ratio', 0.1))
        
        # Serialize update
        update_bytes = self._serialize_update(update)
        
        elapsed = time.time() - start_time
        
        metrics = {
            'num_samples': total_samples,
            'loss': total_loss / (epochs * total_samples) if total_samples > 0 else 0,
            'epochs': epochs,
            'training_time_seconds': elapsed,
            'dp_enabled': self.dp_enabled
        }
        
        if self.dp_enabled:
            metrics['epsilon_spent'] = self._get_epsilon_spent()
        
        logger.info(
            f"Training complete: samples={total_samples}, "
            f"loss={metrics['loss']:.4f}, time={elapsed:.2f}s"
        )
        
        return update_bytes, metrics
    
    def _load_model(self, model_bytes: bytes) -> nn.Module:
        """Load model from bytes"""
        buffer = io.BytesIO(model_bytes)
        
        try:
            # Try loading as state dict
            state_dict = torch.load(buffer, map_location=self.device)
            
            # Create model architecture
            model = self._create_model_from_config()
            model.load_state_dict(state_dict)
            
            return model
        except:
            # Try loading as full model
            buffer.seek(0)
            return torch.load(buffer, map_location=self.device)
    
    def _create_model_from_config(self) -> nn.Module:
        """Create model based on configuration"""
        arch = self.model_config.get('architecture', 'simple_cnn')
        
        if arch == 'simple_cnn':
            return SimpleCNN()
        elif arch == 'mlp':
            return SimpleMLP(
                input_dim=self.model_config.get('input_dim', 784),
                hidden_dims=self.model_config.get('hidden_dims', [256, 128]),
                output_dim=self.model_config.get('output_dim', 10)
            )
        else:
            raise ValueError(f"Unknown architecture: {arch}")
    
    def _load_data(self, batch_size: int) -> DataLoader:
        """Load local training data"""
        # In production, load from data_path
        # For now, create dummy data
        dataset = DummyDataset(num_samples=1000)
        
        return DataLoader(
            dataset,
            batch_size=batch_size,
            shuffle=True,
            num_workers=0
        )
    
    def _get_model_params(self, model: nn.Module) -> Dict[str, torch.Tensor]:
        """Extract model parameters"""
        return {
            name: param.clone().detach()
            for name, param in model.named_parameters()
        }
    
    def _compute_update(
        self,
        initial: Dict[str, torch.Tensor],
        final: Dict[str, torch.Tensor]
    ) -> Dict[str, torch.Tensor]:
        """Compute parameter update (delta)"""
        return {
            name: final[name] - initial[name]
            for name in initial.keys()
        }
    
    def _serialize_update(self, update: Dict[str, torch.Tensor]) -> bytes:
        """Serialize update to bytes"""
        # Convert to numpy for serialization
        np_update = {
            name: tensor.cpu().numpy().tolist()
            for name, tensor in update.items()
        }
        
        return json.dumps({
            'weights': np_update,
            'format': 'delta'
        }).encode('utf-8')
    
    def _apply_dp(
        self,
        model: nn.Module,
        optimizer: torch.optim.Optimizer,
        dataloader: DataLoader
    ) -> Tuple[nn.Module, torch.optim.Optimizer, DataLoader]:
        """Apply differential privacy using Opacus"""
        try:
            from opacus import PrivacyEngine
            
            privacy_engine = PrivacyEngine()
            
            model, optimizer, dataloader = privacy_engine.make_private(
                module=model,
                optimizer=optimizer,
                data_loader=dataloader,
                noise_multiplier=self.dp_config.get('noise_multiplier', 1.0),
                max_grad_norm=self.dp_config.get('max_grad_norm', 1.0)
            )
            
            self._privacy_engine = privacy_engine
            
            logger.info("Differential privacy enabled via Opacus")
            
        except ImportError:
            logger.warning("Opacus not installed, DP disabled")
        
        return model, optimizer, dataloader
    
    def _clip_gradients(self, model: nn.Module):
        """Clip gradients for DP"""
        max_norm = self.dp_config.get('max_grad_norm', 1.0)
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm)
    
    def _get_epsilon_spent(self) -> float:
        """Get privacy budget spent"""
        if hasattr(self, '_privacy_engine'):
            return self._privacy_engine.get_epsilon(
                delta=self.dp_config.get('delta', 1e-5)
            )
        return 0.0
    
    def _compress_update(
        self,
        update: Dict[str, torch.Tensor],
        ratio: float
    ) -> Dict[str, torch.Tensor]:
        """
        Compress update using top-k sparsification
        
        Keep only top k% of gradients by magnitude
        """
        compressed = {}
        
        for name, tensor in update.items():
            flat = tensor.flatten()
            k = max(1, int(len(flat) * ratio))
            
            # Get top-k values and indices
            values, indices = torch.topk(flat.abs(), k)
            
            # Create sparse representation
            sparse = torch.zeros_like(flat)
            sparse[indices] = flat[indices]
            
            compressed[name] = sparse.reshape(tensor.shape)
        
        return compressed


class SimpleCNN(nn.Module):
    """Simple CNN for image classification"""
    
    def __init__(self):
        super().__init__()
        self.conv1 = nn.Conv2d(1, 32, 3, 1)
        self.conv2 = nn.Conv2d(32, 64, 3, 1)
        self.fc1 = nn.Linear(9216, 128)
        self.fc2 = nn.Linear(128, 10)
    
    def forward(self, x):
        x = torch.relu(self.conv1(x))
        x = torch.relu(self.conv2(x))
        x = torch.max_pool2d(x, 2)
        x = torch.flatten(x, 1)
        x = torch.relu(self.fc1(x))
        x = self.fc2(x)
        return x


class SimpleMLP(nn.Module):
    """Simple MLP for tabular data"""
    
    def __init__(self, input_dim: int, hidden_dims: List[int], output_dim: int):
        super().__init__()
        
        layers = []
        prev_dim = input_dim
        
        for hidden_dim in hidden_dims:
            layers.append(nn.Linear(prev_dim, hidden_dim))
            layers.append(nn.ReLU())
            layers.append(nn.Dropout(0.2))
            prev_dim = hidden_dim
        
        layers.append(nn.Linear(prev_dim, output_dim))
        
        self.network = nn.Sequential(*layers)
    
    def forward(self, x):
        return self.network(x)


class DummyDataset(Dataset):
    """Dummy dataset for testing"""
    
    def __init__(self, num_samples: int = 1000):
        self.num_samples = num_samples
        self.data = torch.randn(num_samples, 1, 28, 28)
        self.targets = torch.randint(0, 10, (num_samples,))
    
    def __len__(self):
        return self.num_samples
    
    def __getitem__(self, idx):
        return self.data[idx], self.targets[idx]
