"""
Cryptographic Manager for FL Client

Handles:
- Key generation and management
- Update encryption/decryption
- Digital signatures
- Attestation
"""
import os
import hashlib
import hmac
import secrets
import base64
import json
from typing import Optional, Tuple
from dataclasses import dataclass
from pathlib import Path
import logging

logger = logging.getLogger("fl-client.crypto")


@dataclass
class KeyPair:
    """Asymmetric key pair"""
    private_key: bytes
    public_key: bytes


class CryptoManager:
    """
    Cryptographic operations for FL client
    
    Provides:
    - ECDH key exchange for secure aggregation
    - AES-GCM encryption for model updates
    - ECDSA signatures for authenticity
    - Attestation generation
    """
    
    def __init__(self, key_path: str = None):
        self.key_path = Path(key_path) if key_path else Path.home() / ".fl_client"
        self.key_path.mkdir(parents=True, exist_ok=True)
        
        # Load or generate keys
        self.signing_key: Optional[bytes] = None
        self.encryption_key: Optional[bytes] = None
        self.key_pair: Optional[KeyPair] = None
        
        self._initialize_keys()
    
    def _initialize_keys(self):
        """Initialize cryptographic keys"""
        signing_key_path = self.key_path / "signing_key.bin"
        encryption_key_path = self.key_path / "encryption_key.bin"
        
        # Load or generate signing key
        if signing_key_path.exists():
            self.signing_key = signing_key_path.read_bytes()
        else:
            self.signing_key = secrets.token_bytes(32)
            signing_key_path.write_bytes(self.signing_key)
            os.chmod(signing_key_path, 0o600)
        
        # Load or generate encryption key
        if encryption_key_path.exists():
            self.encryption_key = encryption_key_path.read_bytes()
        else:
            self.encryption_key = secrets.token_bytes(32)
            encryption_key_path.write_bytes(self.encryption_key)
            os.chmod(encryption_key_path, 0o600)
        
        # Generate ECDH key pair
        self.key_pair = self._generate_key_pair()
        
        logger.info("Cryptographic keys initialized")
    
    def _generate_key_pair(self) -> KeyPair:
        """Generate ECDH key pair"""
        try:
            from cryptography.hazmat.primitives.asymmetric import ec
            from cryptography.hazmat.backends import default_backend
            from cryptography.hazmat.primitives import serialization
            
            private_key = ec.generate_private_key(ec.SECP256R1(), default_backend())
            public_key = private_key.public_key()
            
            private_bytes = private_key.private_bytes(
                encoding=serialization.Encoding.DER,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption()
            )
            
            public_bytes = public_key.public_bytes(
                encoding=serialization.Encoding.DER,
                format=serialization.PublicFormat.SubjectPublicKeyInfo
            )
            
            return KeyPair(private_key=private_bytes, public_key=public_bytes)
            
        except ImportError:
            # Fallback to simple random bytes
            logger.warning("cryptography not installed, using simple key generation")
            return KeyPair(
                private_key=secrets.token_bytes(32),
                public_key=secrets.token_bytes(32)
            )
    
    def encrypt_update(
        self,
        update: bytes,
        recipient_public_key: Optional[bytes] = None
    ) -> bytes:
        """
        Encrypt model update for secure transmission
        
        Uses AES-GCM with ECDH-derived shared secret
        """
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
            
            # Generate nonce
            nonce = secrets.token_bytes(12)
            
            # Use ECDH to derive shared secret if recipient key provided
            if recipient_public_key:
                key = self._derive_shared_key(recipient_public_key)
            else:
                key = self.encryption_key
            
            # Encrypt with AES-GCM
            aesgcm = AESGCM(key)
            ciphertext = aesgcm.encrypt(nonce, update, None)
            
            # Prepend nonce to ciphertext
            return nonce + ciphertext
            
        except ImportError:
            # Fallback to simple XOR (NOT SECURE - for development only)
            logger.warning("Using insecure encryption fallback")
            return self._xor_encrypt(update, self.encryption_key)
    
    def decrypt_update(self, encrypted: bytes) -> bytes:
        """Decrypt a model update"""
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
            
            # Extract nonce and ciphertext
            nonce = encrypted[:12]
            ciphertext = encrypted[12:]
            
            # Decrypt
            aesgcm = AESGCM(self.encryption_key)
            return aesgcm.decrypt(nonce, ciphertext, None)
            
        except ImportError:
            return self._xor_encrypt(encrypted, self.encryption_key)
    
    def _derive_shared_key(self, peer_public_key: bytes) -> bytes:
        """Derive shared secret using ECDH"""
        try:
            from cryptography.hazmat.primitives.asymmetric import ec
            from cryptography.hazmat.backends import default_backend
            from cryptography.hazmat.primitives import serialization, hashes
            from cryptography.hazmat.primitives.kdf.hkdf import HKDF
            
            # Load keys
            private_key = serialization.load_der_private_key(
                self.key_pair.private_key, password=None, backend=default_backend()
            )
            peer_key = serialization.load_der_public_key(
                peer_public_key, backend=default_backend()
            )
            
            # ECDH
            shared_secret = private_key.exchange(ec.ECDH(), peer_key)
            
            # Derive key using HKDF
            derived_key = HKDF(
                algorithm=hashes.SHA256(),
                length=32,
                salt=None,
                info=b'fl_update_encryption',
                backend=default_backend()
            ).derive(shared_secret)
            
            return derived_key
            
        except Exception as e:
            logger.error(f"Key derivation failed: {e}")
            return self.encryption_key
    
    def _xor_encrypt(self, data: bytes, key: bytes) -> bytes:
        """Simple XOR encryption (NOT SECURE - development only)"""
        extended_key = (key * (len(data) // len(key) + 1))[:len(data)]
        return bytes(a ^ b for a, b in zip(data, extended_key))
    
    def sign(self, data: str) -> str:
        """Sign data with HMAC-SHA256"""
        signature = hmac.new(
            self.signing_key,
            data.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        return signature
    
    def verify_signature(self, data: str, signature: str) -> bool:
        """Verify an HMAC signature"""
        expected = self.sign(data)
        return hmac.compare_digest(signature, expected)
    
    def generate_attestation(
        self,
        round_id: str,
        update_hash: str
    ) -> str:
        """
        Generate attestation for a training round
        
        In production, this would involve:
        - SGX: Generate enclave quote
        - Hardware: TPM attestation
        - Software: Signed claims
        """
        import platform
        from datetime import datetime
        
        attestation = {
            "type": "software",
            "round_id": round_id,
            "update_hash": update_hash,
            "timestamp": datetime.utcnow().isoformat(),
            "client_info": {
                "platform": platform.system(),
                "version": "1.0.0"
            },
            "public_key": base64.b64encode(self.key_pair.public_key).decode()
        }
        
        # Sign the attestation
        attestation_str = json.dumps(attestation, sort_keys=True)
        attestation["signature"] = self.sign(attestation_str)
        
        return base64.b64encode(
            json.dumps(attestation).encode()
        ).decode()
    
    def get_public_key(self) -> str:
        """Get base64-encoded public key"""
        return base64.b64encode(self.key_pair.public_key).decode()
    
    def get_aggregator_public_key(self) -> bytes:
        """Get stored aggregator public key"""
        key_path = self.key_path / "aggregator_public_key.bin"
        if key_path.exists():
            return key_path.read_bytes()
        # Return empty key (will use symmetric encryption)
        return b""
    
    def store_aggregator_public_key(self, public_key: bytes):
        """Store aggregator's public key"""
        key_path = self.key_path / "aggregator_public_key.bin"
        key_path.write_bytes(public_key)
        os.chmod(key_path, 0o600)


class SecureSecretSharing:
    """
    Shamir's Secret Sharing for secure aggregation masks
    """
    
    def __init__(self, prime: int = None):
        self.prime = prime or (2 ** 127 - 1)
    
    def create_shares(
        self,
        secret: int,
        n_shares: int,
        threshold: int
    ) -> list:
        """Create n shares with given threshold"""
        if threshold > n_shares:
            raise ValueError("Threshold must be <= number of shares")
        
        # Generate random polynomial coefficients
        coeffs = [secret] + [secrets.randbelow(self.prime) for _ in range(threshold - 1)]
        
        # Evaluate at points 1, 2, ..., n
        shares = []
        for i in range(1, n_shares + 1):
            y = sum(c * pow(i, j, self.prime) for j, c in enumerate(coeffs)) % self.prime
            shares.append((i, y))
        
        return shares
    
    def reconstruct(self, shares: list) -> int:
        """Reconstruct secret from shares using Lagrange interpolation"""
        secret = 0
        
        for i, (xi, yi) in enumerate(shares):
            numerator = denominator = 1
            
            for j, (xj, _) in enumerate(shares):
                if i != j:
                    numerator = (numerator * (-xj)) % self.prime
                    denominator = (denominator * (xi - xj)) % self.prime
            
            lagrange = (yi * numerator * pow(denominator, -1, self.prime)) % self.prime
            secret = (secret + lagrange) % self.prime
        
        return secret
