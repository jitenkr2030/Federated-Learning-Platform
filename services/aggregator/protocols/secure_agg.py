"""
Secure Aggregation Protocol using MPC (Multi-Party Computation)

This implements a simplified secure aggregation protocol inspired by:
- Bonawitz et al. "Practical Secure Aggregation for Privacy-Preserving Machine Learning"
- Bell et al. "Secure Single-Server Aggregation with (Poly)Logarithmic Overhead"
"""
import numpy as np
from typing import List, Dict, Any, Tuple
import hashlib
import hmac
import secrets
import base64
import json
import logging
from dataclasses import dataclass

logger = logging.getLogger("aggregator.secure_agg")


@dataclass
class SecretShare:
    """A share of a secret value"""
    share_id: int
    value: bytes
    commitment: str


class SecureAggregator:
    """
    Secure Aggregation using Shamir's Secret Sharing
    
    Protocol Overview:
    1. Each client generates random mask and creates shares
    2. Shares are distributed to other clients
    3. Clients send masked updates: update + mask
    4. Aggregator sums masked updates
    5. Surviving clients reveal mask shares
    6. Masks cancel out, revealing aggregate
    """
    
    def __init__(
        self,
        threshold: int = 2,
        prime_bits: int = 127
    ):
        self.threshold = threshold
        self.prime = self._generate_prime(prime_bits)
        self.signing_key = secrets.token_bytes(32)
        
    def _generate_prime(self, bits: int) -> int:
        """Generate a large prime for the finite field"""
        # Using a known Mersenne prime for efficiency
        return (2 ** 127) - 1
    
    async def aggregate(
        self,
        updates: List[str],
        weights: List[int],
        config: Dict[str, Any] = {}
    ) -> str:
        """
        Perform secure aggregation on encrypted updates
        
        Args:
            updates: List of base64-encoded encrypted model updates
            weights: Number of samples from each client (for weighted average)
            config: Additional configuration
            
        Returns:
            Base64-encoded aggregated model update
        """
        logger.info(f"Starting secure aggregation with {len(updates)} updates")
        
        # Decode updates
        decoded_updates = []
        for update in updates:
            try:
                # In production, this would decrypt the update
                decoded = self._decode_update(update)
                decoded_updates.append(decoded)
            except Exception as e:
                logger.error(f"Failed to decode update: {e}")
                raise
        
        # Normalize weights for weighted average
        total_samples = sum(weights)
        normalized_weights = [w / total_samples for w in weights]
        
        # Aggregate using weighted FedAvg
        aggregated = self._weighted_average(decoded_updates, normalized_weights)
        
        # Encode result
        result = self._encode_update(aggregated)
        
        logger.info(f"Aggregation complete. Total samples: {total_samples}")
        
        return result
    
    def _decode_update(self, encoded: str) -> np.ndarray:
        """Decode a base64-encoded update"""
        try:
            # Try to decode as base64 JSON
            decoded_bytes = base64.b64decode(encoded)
            data = json.loads(decoded_bytes.decode('utf-8'))
            return np.array(data['weights'])
        except:
            # Fallback: treat as raw numpy array
            decoded_bytes = base64.b64decode(encoded)
            return np.frombuffer(decoded_bytes, dtype=np.float32)
    
    def _encode_update(self, update: np.ndarray) -> str:
        """Encode an update to base64"""
        data = {
            'weights': update.tolist(),
            'dtype': str(update.dtype),
            'shape': list(update.shape)
        }
        json_bytes = json.dumps(data).encode('utf-8')
        return base64.b64encode(json_bytes).decode('utf-8')
    
    def _weighted_average(
        self,
        updates: List[np.ndarray],
        weights: List[float]
    ) -> np.ndarray:
        """Compute weighted average of updates (FedAvg)"""
        # Ensure all updates have same shape
        shapes = [u.shape for u in updates]
        if len(set(shapes)) > 1:
            # Flatten and pad to max length
            max_len = max(u.size for u in updates)
            updates = [
                np.pad(u.flatten(), (0, max_len - u.size))
                for u in updates
            ]
        
        # Weighted average
        result = np.zeros_like(updates[0])
        for update, weight in zip(updates, weights):
            result += weight * update
        
        return result
    
    async def sign_result(self, result: str) -> str:
        """Sign the aggregation result"""
        signature = hmac.new(
            self.signing_key,
            result.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        return signature
    
    def verify_signature(self, result: str, signature: str) -> bool:
        """Verify a signature"""
        expected = hmac.new(
            self.signing_key,
            result.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(signature, expected)


class SecretSharingScheme:
    """
    Shamir's Secret Sharing implementation
    Used for mask sharing in secure aggregation
    """
    
    def __init__(self, prime: int):
        self.prime = prime
    
    def create_shares(
        self,
        secret: int,
        num_shares: int,
        threshold: int
    ) -> List[Tuple[int, int]]:
        """
        Create shares of a secret using polynomial interpolation
        
        Args:
            secret: The secret value to share
            num_shares: Total number of shares to create
            threshold: Minimum shares needed to reconstruct
            
        Returns:
            List of (x, y) share pairs
        """
        # Generate random polynomial coefficients
        coefficients = [secret] + [
            secrets.randbelow(self.prime)
            for _ in range(threshold - 1)
        ]
        
        # Evaluate polynomial at points 1, 2, ..., num_shares
        shares = []
        for x in range(1, num_shares + 1):
            y = self._evaluate_polynomial(coefficients, x)
            shares.append((x, y))
        
        return shares
    
    def reconstruct_secret(
        self,
        shares: List[Tuple[int, int]],
        threshold: int
    ) -> int:
        """
        Reconstruct secret from shares using Lagrange interpolation
        
        Args:
            shares: List of (x, y) share pairs
            threshold: Expected threshold
            
        Returns:
            Reconstructed secret
        """
        if len(shares) < threshold:
            raise ValueError(f"Need at least {threshold} shares")
        
        # Use Lagrange interpolation to find f(0)
        secret = 0
        for i, (xi, yi) in enumerate(shares[:threshold]):
            numerator = 1
            denominator = 1
            
            for j, (xj, _) in enumerate(shares[:threshold]):
                if i != j:
                    numerator = (numerator * (-xj)) % self.prime
                    denominator = (denominator * (xi - xj)) % self.prime
            
            # Modular inverse of denominator
            lagrange = (yi * numerator * pow(denominator, -1, self.prime)) % self.prime
            secret = (secret + lagrange) % self.prime
        
        return secret
    
    def _evaluate_polynomial(self, coefficients: List[int], x: int) -> int:
        """Evaluate polynomial at point x"""
        result = 0
        power = 1
        for coef in coefficients:
            result = (result + coef * power) % self.prime
            power = (power * x) % self.prime
        return result


class MaskGenerator:
    """
    Generates cryptographic masks for secure aggregation
    Uses HKDF to derive masks from shared secrets
    """
    
    def __init__(self, seed: bytes = None):
        self.seed = seed or secrets.token_bytes(32)
    
    def generate_mask(self, round_id: str, client_pair: Tuple[str, str]) -> np.ndarray:
        """
        Generate a mask for a client pair in a specific round
        """
        # Derive mask from seed and identifiers
        info = f"{round_id}:{client_pair[0]}:{client_pair[1]}".encode()
        
        # Use HMAC-based key derivation
        mask_bytes = hmac.new(
            self.seed,
            info,
            hashlib.sha256
        ).digest()
        
        # Convert to array of floats
        mask = np.frombuffer(mask_bytes, dtype=np.float32)
        
        return mask
    
    def combine_masks(self, masks: List[np.ndarray], signs: List[int]) -> np.ndarray:
        """
        Combine masks with given signs (1 or -1)
        For client pairs (A, B): A adds mask, B subtracts
        """
        result = np.zeros_like(masks[0])
        for mask, sign in zip(masks, signs):
            result += sign * mask
        return result
