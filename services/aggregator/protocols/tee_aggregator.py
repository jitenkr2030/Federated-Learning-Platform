"""
Trusted Execution Environment (TEE) Aggregator

Supports:
- Intel SGX enclaves
- AWS Nitro Enclaves
- AMD SEV (future)

The aggregator runs inside a hardware-secured enclave where:
- Code and data are encrypted in memory
- Remote attestation proves code integrity
- Even cloud provider cannot see plaintext data
"""
import numpy as np
from typing import List, Dict, Any, Optional
import hashlib
import hmac
import base64
import json
import logging
import secrets
from dataclasses import dataclass
from enum import Enum
from abc import ABC, abstractmethod

logger = logging.getLogger("aggregator.tee")


class TEEType(str, Enum):
    """Supported TEE types"""
    SGX = "sgx"
    NITRO = "nitro"
    SEV = "sev"


@dataclass
class AttestationReport:
    """Remote attestation report"""
    tee_type: TEEType
    measurement: str  # Hash of enclave code
    report_data: str  # Custom data included in attestation
    signature: str
    timestamp: str
    enclave_id: str


class TEEAggregator:
    """
    TEE-based secure aggregation
    
    In production, this would run inside an actual enclave.
    This implementation simulates the behavior for development.
    """
    
    def __init__(self, tee_type: TEEType = TEEType.SGX):
        self.tee_type = tee_type
        self.enclave_id = secrets.token_hex(16)
        self.signing_key = secrets.token_bytes(32)
        self.measurement = self._compute_measurement()
        
        logger.info(f"Initialized TEE aggregator: type={tee_type}, id={self.enclave_id}")
    
    def _compute_measurement(self) -> str:
        """
        Compute enclave measurement (MRENCLAVE for SGX)
        In production, this is computed by the hardware
        """
        # Hash of the enclave code
        code_hash = hashlib.sha256(
            f"fl_aggregator_v1.0_{self.tee_type}".encode()
        ).hexdigest()
        return code_hash
    
    async def aggregate(
        self,
        updates: List[str],
        weights: List[int],
        config: Dict[str, Any] = {}
    ) -> str:
        """
        Perform aggregation inside TEE
        
        In a real TEE:
        1. Encrypted updates are sent to enclave
        2. Enclave decrypts using its sealed keys
        3. Aggregation happens in protected memory
        4. Result is encrypted and signed
        """
        logger.info(f"TEE aggregation: {len(updates)} updates in enclave {self.enclave_id}")
        
        # Decrypt and decode updates
        decoded_updates = []
        for update in updates:
            decoded = self._decrypt_and_decode(update)
            decoded_updates.append(decoded)
        
        # Normalize weights
        total_samples = sum(weights)
        normalized_weights = [w / total_samples for w in weights]
        
        # Perform weighted averaging
        aggregated = self._weighted_average(decoded_updates, normalized_weights)
        
        # Encrypt and encode result
        result = self._encode_and_encrypt(aggregated)
        
        logger.info(f"TEE aggregation complete. Total samples: {total_samples}")
        
        return result
    
    def _decrypt_and_decode(self, encrypted_update: str) -> np.ndarray:
        """
        Decrypt update using enclave's sealed key
        In production, uses SGX sealing or Nitro KMS
        """
        try:
            # Decode base64
            decoded_bytes = base64.b64decode(encrypted_update)
            
            # In production, decrypt here using enclave key
            # For now, assume it's JSON-encoded weights
            try:
                data = json.loads(decoded_bytes.decode('utf-8'))
                return np.array(data.get('weights', data))
            except json.JSONDecodeError:
                return np.frombuffer(decoded_bytes, dtype=np.float32)
                
        except Exception as e:
            logger.error(f"Decryption failed: {e}")
            raise
    
    def _encode_and_encrypt(self, update: np.ndarray) -> str:
        """
        Encrypt and encode the aggregated result
        """
        data = {
            'weights': update.tolist(),
            'dtype': str(update.dtype),
            'shape': list(update.shape),
            'enclave_id': self.enclave_id
        }
        json_bytes = json.dumps(data).encode('utf-8')
        
        # In production, encrypt with recipient's public key
        return base64.b64encode(json_bytes).decode('utf-8')
    
    def _weighted_average(
        self,
        updates: List[np.ndarray],
        weights: List[float]
    ) -> np.ndarray:
        """Compute weighted average (FedAvg)"""
        # Handle different shapes
        max_len = max(u.size for u in updates)
        normalized = [
            np.pad(u.flatten(), (0, max_len - u.size))
            for u in updates
        ]
        
        result = np.zeros(max_len, dtype=np.float32)
        for update, weight in zip(normalized, weights):
            result += weight * update
        
        return result
    
    async def sign_result(self, result: str) -> str:
        """
        Sign result with enclave's attestation key
        Signature is verifiable via remote attestation
        """
        # Include enclave measurement in signature
        to_sign = f"{self.measurement}:{result}"
        
        signature = hmac.new(
            self.signing_key,
            to_sign.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        return signature
    
    async def get_attestation_report(self) -> Dict[str, Any]:
        """
        Generate remote attestation report
        
        In production:
        - SGX: Generate quote via DCAP or EPID
        - Nitro: Call /attestation/document endpoint
        """
        from datetime import datetime
        
        report_data = {
            "enclave_id": self.enclave_id,
            "purpose": "fl_aggregation",
            "version": "1.0"
        }
        
        report = AttestationReport(
            tee_type=self.tee_type,
            measurement=self.measurement,
            report_data=json.dumps(report_data),
            signature=self._generate_attestation_signature(report_data),
            timestamp=datetime.utcnow().isoformat(),
            enclave_id=self.enclave_id
        )
        
        return {
            "tee_type": report.tee_type.value,
            "measurement": report.measurement,
            "report_data": report.report_data,
            "signature": report.signature,
            "timestamp": report.timestamp,
            "enclave_id": report.enclave_id
        }
    
    def _generate_attestation_signature(self, data: Dict) -> str:
        """Generate attestation signature"""
        to_sign = f"{self.measurement}:{json.dumps(data, sort_keys=True)}"
        return hmac.new(
            self.signing_key,
            to_sign.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
    
    async def verify_client_attestation(
        self,
        attestation_blob: str,
        expected_measurement: Optional[str] = None
    ) -> bool:
        """
        Verify a client's attestation report
        
        In production:
        - Verify signature with attestation service
        - Check measurement matches expected value
        - Verify freshness (nonce, timestamp)
        """
        try:
            report = json.loads(base64.b64decode(attestation_blob))
            
            # Verify measurement if expected
            if expected_measurement:
                if report.get('measurement') != expected_measurement:
                    logger.warning("Measurement mismatch in attestation")
                    return False
            
            # In production, verify with Intel IAS or AWS Nitro
            return True
            
        except Exception as e:
            logger.error(f"Attestation verification failed: {e}")
            return False


class SGXEnclave:
    """
    Intel SGX Enclave operations
    
    In production, this would use the SGX SDK:
    - sgx_create_enclave()
    - sgx_ecall() for enclave calls
    - DCAP or EPID attestation
    """
    
    def __init__(self, enclave_path: str = None):
        self.enclave_path = enclave_path
        self.enclave_id = None
        self.mrenclave = None
        self.mrsigner = None
    
    def load_enclave(self) -> bool:
        """Load the enclave binary"""
        # In production: sgx_create_enclave()
        logger.info(f"Loading SGX enclave from {self.enclave_path}")
        return True
    
    def get_quote(self, report_data: bytes) -> bytes:
        """Get attestation quote"""
        # In production: sgx_get_quote()
        return b"SGX_QUOTE_PLACEHOLDER"
    
    def seal_data(self, data: bytes) -> bytes:
        """Seal data to enclave (encrypted with enclave key)"""
        # In production: sgx_seal_data()
        return data
    
    def unseal_data(self, sealed: bytes) -> bytes:
        """Unseal data inside enclave"""
        # In production: sgx_unseal_data()
        return sealed


class NitroEnclave:
    """
    AWS Nitro Enclave operations
    
    In production:
    - Uses Nitro CLI to launch enclave
    - Communicates via vsock
    - Attestation via Nitro attestation document
    """
    
    def __init__(self, enclave_cid: int = None):
        self.enclave_cid = enclave_cid
        self.vsock_port = 5000
    
    def launch_enclave(self, eif_path: str, memory_mib: int = 512) -> bool:
        """Launch Nitro enclave from EIF file"""
        # In production: nitro-cli run-enclave
        logger.info(f"Launching Nitro enclave from {eif_path}")
        return True
    
    def get_attestation_document(self, user_data: bytes = None) -> bytes:
        """Get Nitro attestation document"""
        # In production: call /attestation/document via vsock
        return b"NITRO_ATTESTATION_PLACEHOLDER"
    
    def decrypt_with_kms(self, ciphertext: bytes) -> bytes:
        """Decrypt using KMS key (only accessible from enclave)"""
        # In production: AWS KMS with enclave attestation
        return ciphertext
