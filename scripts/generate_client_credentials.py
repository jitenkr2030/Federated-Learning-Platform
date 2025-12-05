#!/usr/bin/env python3
"""
Generate client credentials for FL client registration.

This script generates secure credentials for new FL clients,
including API keys and cryptographic key pairs.
"""

import argparse
import base64
import json
import secrets
import sys
from datetime import datetime
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def generate_api_key(prefix: str = "fl") -> str:
    """Generate a secure API key."""
    random_bytes = secrets.token_bytes(32)
    key = base64.urlsafe_b64encode(random_bytes).decode("utf-8").rstrip("=")
    return f"{prefix}_{key}"


def generate_key_pair():
    """Generate RSA key pair for secure communication."""
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )

    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )

    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    return private_pem.decode("utf-8"), public_pem.decode("utf-8")


def main():
    parser = argparse.ArgumentParser(
        description="Generate FL client credentials"
    )
    parser.add_argument(
        "--client-name",
        required=True,
        help="Name for the client",
    )
    parser.add_argument(
        "--consortium-id",
        required=True,
        help="Consortium ID the client belongs to",
    )
    parser.add_argument(
        "--output-dir",
        default="./credentials",
        help="Directory to save credentials",
    )
    parser.add_argument(
        "--generate-keys",
        action="store_true",
        help="Generate RSA key pair for secure aggregation",
    )

    args = parser.parse_args()

    # Create output directory
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Generate credentials
    client_id = f"client_{secrets.token_hex(8)}"
    client_secret = generate_api_key("flc")

    credentials = {
        "client_id": client_id,
        "client_secret": client_secret,
        "client_name": args.client_name,
        "consortium_id": args.consortium_id,
        "generated_at": datetime.utcnow().isoformat(),
    }

    # Generate key pair if requested
    if args.generate_keys:
        private_key, public_key = generate_key_pair()

        # Save private key
        private_key_path = output_dir / f"{client_id}_private.pem"
        with open(private_key_path, "w") as f:
            f.write(private_key)
        private_key_path.chmod(0o600)

        # Save public key
        public_key_path = output_dir / f"{client_id}_public.pem"
        with open(public_key_path, "w") as f:
            f.write(public_key)

        credentials["private_key_path"] = str(private_key_path)
        credentials["public_key_path"] = str(public_key_path)

        print(f"Private key saved to: {private_key_path}")
        print(f"Public key saved to:  {public_key_path}")

    # Save credentials
    credentials_path = output_dir / f"{client_id}_credentials.json"
    with open(credentials_path, "w") as f:
        json.dump(credentials, f, indent=2)
    credentials_path.chmod(0o600)

    print(f"\nCredentials saved to: {credentials_path}")
    print("\n" + "=" * 50)
    print("CLIENT CREDENTIALS (store securely)")
    print("=" * 50)
    print(f"Client ID:     {client_id}")
    print(f"Client Secret: {client_secret}")
    print(f"Consortium:    {args.consortium_id}")
    print("=" * 50)
    print("\nWARNING: Store these credentials securely.")
    print("The client_secret will not be shown again.")


if __name__ == "__main__":
    main()
