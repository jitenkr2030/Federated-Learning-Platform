"""
Unit tests for Secure Aggregation protocols
"""
import pytest
import numpy as np
import base64
import json

# Import from aggregator service
import sys
sys.path.insert(0, 'services/aggregator')

from protocols.secure_agg import (
    SecureAggregator,
    SecretSharingScheme,
    MaskGenerator
)


class TestSecureAggregator:
    """Tests for SecureAggregator class"""
    
    @pytest.fixture
    def aggregator(self):
        return SecureAggregator(threshold=2)
    
    def encode_update(self, weights):
        """Helper to encode updates"""
        data = {'weights': weights.tolist()}
        return base64.b64encode(json.dumps(data).encode()).decode()
    
    @pytest.mark.asyncio
    async def test_aggregate_simple(self, aggregator):
        """Test basic aggregation with 2 clients"""
        # Two clients with equal samples
        update1 = self.encode_update(np.array([1.0, 2.0, 3.0]))
        update2 = self.encode_update(np.array([3.0, 4.0, 5.0]))
        
        result = await aggregator.aggregate(
            updates=[update1, update2],
            weights=[100, 100]
        )
        
        # Decode result
        decoded = json.loads(base64.b64decode(result))
        result_weights = np.array(decoded['weights'])
        
        # Should be average: [2.0, 3.0, 4.0]
        expected = np.array([2.0, 3.0, 4.0])
        np.testing.assert_array_almost_equal(result_weights, expected)
    
    @pytest.mark.asyncio
    async def test_aggregate_weighted(self, aggregator):
        """Test weighted aggregation (FedAvg)"""
        update1 = self.encode_update(np.array([1.0, 1.0]))
        update2 = self.encode_update(np.array([5.0, 5.0]))
        
        # Client 2 has 3x more samples
        result = await aggregator.aggregate(
            updates=[update1, update2],
            weights=[100, 300]  # 25% and 75%
        )
        
        decoded = json.loads(base64.b64decode(result))
        result_weights = np.array(decoded['weights'])
        
        # Weighted: 0.25 * [1,1] + 0.75 * [5,5] = [4, 4]
        expected = np.array([4.0, 4.0])
        np.testing.assert_array_almost_equal(result_weights, expected)
    
    @pytest.mark.asyncio
    async def test_aggregate_multiple_clients(self, aggregator):
        """Test aggregation with 5 clients"""
        updates = [
            self.encode_update(np.array([i * 1.0, i * 2.0]))
            for i in range(1, 6)
        ]
        weights = [100] * 5  # Equal weights
        
        result = await aggregator.aggregate(updates=updates, weights=weights)
        
        decoded = json.loads(base64.b64decode(result))
        result_weights = np.array(decoded['weights'])
        
        # Average of [1,2], [2,4], [3,6], [4,8], [5,10] = [3, 6]
        expected = np.array([3.0, 6.0])
        np.testing.assert_array_almost_equal(result_weights, expected)
    
    @pytest.mark.asyncio
    async def test_sign_and_verify(self, aggregator):
        """Test result signing"""
        result = "test_aggregation_result"
        
        signature = await aggregator.sign_result(result)
        
        assert signature is not None
        assert len(signature) == 64  # SHA256 hex
        assert aggregator.verify_signature(result, signature)
        assert not aggregator.verify_signature("tampered", signature)


class TestSecretSharingScheme:
    """Tests for Shamir's Secret Sharing"""
    
    @pytest.fixture
    def scheme(self):
        return SecretSharingScheme(prime=(2**127 - 1))
    
    def test_create_and_reconstruct(self, scheme):
        """Test basic secret sharing"""
        secret = 12345
        shares = scheme.create_shares(secret, n_shares=5, threshold=3)
        
        assert len(shares) == 5
        
        # Reconstruct with exactly threshold shares
        reconstructed = scheme.reconstruct_secret(shares[:3], threshold=3)
        assert reconstructed == secret
    
    def test_reconstruct_with_extra_shares(self, scheme):
        """Test reconstruction with more than threshold shares"""
        secret = 99999
        shares = scheme.create_shares(secret, n_shares=5, threshold=3)
        
        # Use 4 shares (more than threshold)
        reconstructed = scheme.reconstruct_secret(shares[:4], threshold=3)
        assert reconstructed == secret
    
    def test_insufficient_shares(self, scheme):
        """Test that insufficient shares raise error"""
        secret = 42
        shares = scheme.create_shares(secret, n_shares=5, threshold=3)
        
        with pytest.raises(ValueError):
            scheme.reconstruct_secret(shares[:2], threshold=3)
    
    def test_different_share_subsets(self, scheme):
        """Test reconstruction with different share subsets"""
        secret = 7777
        shares = scheme.create_shares(secret, n_shares=5, threshold=3)
        
        # Different subsets of 3 shares should all work
        subsets = [
            [shares[0], shares[1], shares[2]],
            [shares[0], shares[2], shares[4]],
            [shares[1], shares[3], shares[4]],
        ]
        
        for subset in subsets:
            reconstructed = scheme.reconstruct_secret(subset, threshold=3)
            assert reconstructed == secret


class TestMaskGenerator:
    """Tests for mask generation"""
    
    @pytest.fixture
    def generator(self):
        return MaskGenerator(seed=b"test_seed_for_reproducibility")
    
    def test_deterministic_masks(self, generator):
        """Test that masks are deterministic given same inputs"""
        mask1 = generator.generate_mask("round_1", ("client_A", "client_B"))
        mask2 = generator.generate_mask("round_1", ("client_A", "client_B"))
        
        np.testing.assert_array_equal(mask1, mask2)
    
    def test_different_rounds_different_masks(self, generator):
        """Test that different rounds produce different masks"""
        mask1 = generator.generate_mask("round_1", ("A", "B"))
        mask2 = generator.generate_mask("round_2", ("A", "B"))
        
        assert not np.array_equal(mask1, mask2)
    
    def test_mask_cancellation(self, generator):
        """Test that masks cancel out correctly"""
        # In secure aggregation, client pairs generate matching masks
        # that cancel when summed with opposite signs
        
        mask_ab = generator.generate_mask("r1", ("A", "B"))
        mask_ba = generator.generate_mask("r1", ("A", "B"))  # Same pair
        
        # With opposite signs, they should cancel
        combined = generator.combine_masks([mask_ab, mask_ba], [1, -1])
        
        np.testing.assert_array_almost_equal(combined, np.zeros_like(mask_ab))


# Integration tests
class TestSecureAggregationIntegration:
    """Integration tests for the full secure aggregation flow"""
    
    @pytest.mark.asyncio
    async def test_full_aggregation_flow(self):
        """Test complete aggregation workflow"""
        aggregator = SecureAggregator()
        
        # Simulate 3 clients
        client_updates = []
        for i in range(3):
            weights = np.random.randn(100).astype(np.float32)
            encoded = base64.b64encode(
                json.dumps({'weights': weights.tolist()}).encode()
            ).decode()
            client_updates.append(encoded)
        
        # Aggregate
        result = await aggregator.aggregate(
            updates=client_updates,
            weights=[100, 150, 250]  # Different sample sizes
        )
        
        # Verify result is valid
        decoded = json.loads(base64.b64decode(result))
        assert 'weights' in decoded
        assert len(decoded['weights']) == 100
        
        # Verify signature
        signature = await aggregator.sign_result(result)
        assert aggregator.verify_signature(result, signature)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
