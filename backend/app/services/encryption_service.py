"""Attribute-level encryption: encrypt/decrypt sensitive fields with user-specific keys."""

import base64
import json
from datetime import UTC, datetime
from typing import Any, Optional
from sqlalchemy.orm import sessionmaker

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2
from cryptography.hazmat.backends import default_backend
from os import urandom

from app.db import engine_for
from app.models.capability import EncryptedAttribute


SENSITIVE_FIELDS = {
    "npc": ["secrets", "history"],
    "session": ["notes", "log"],
    "location": ["secrets", "history"],
    "faction": ["secrets", "history"],
}


def derive_key(user_id: str, campaign_id: str, salt: bytes) -> bytes:
    """Derive a user-specific encryption key from user_id + campaign_id."""
    password = f"{user_id}:{campaign_id}".encode()
    kdf = PBKDF2(
        algorithm=hashes.SHA256(),
        length=32,  # AES-256
        salt=salt,
        iterations=100000,
        backend=default_backend(),
    )
    return kdf.derive(password)


def encrypt_value(value: Any, user_id: str, campaign_id: str) -> tuple[str, str, str]:
    """Encrypt a value and return (cipher_text_b64, iv_b64, salt_b64).

    Returns:
        (cipher_text_b64, iv_b64, salt_b64) all base64-encoded
    """
    salt = urandom(16)
    iv = urandom(16)
    key = derive_key(user_id, campaign_id, salt)

    plaintext = json.dumps(value).encode()
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
    encryptor = cipher.encryptor()

    # PKCS7 padding
    padding_length = 16 - (len(plaintext) % 16)
    plaintext_padded = plaintext + bytes([padding_length] * padding_length)

    ciphertext = encryptor.update(plaintext_padded) + encryptor.finalize()

    return (
        base64.b64encode(ciphertext).decode(),
        base64.b64encode(iv).decode(),
        base64.b64encode(salt).decode(),
    )


def decrypt_value(cipher_text_b64: str, iv_b64: str, salt_b64: str, user_id: str, campaign_id: str) -> Any:
    """Decrypt a value using user-specific key."""
    ciphertext = base64.b64decode(cipher_text_b64)
    iv = base64.b64decode(iv_b64)
    salt = base64.b64decode(salt_b64)

    key = derive_key(user_id, campaign_id, salt)
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
    decryptor = cipher.decryptor()

    plaintext_padded = decryptor.update(ciphertext) + decryptor.finalize()

    # Remove PKCS7 padding
    padding_length = plaintext_padded[-1]
    plaintext = plaintext_padded[:-padding_length]

    return json.loads(plaintext.decode())


def encrypt_attribute(
    campaign_id: str,
    entity_id: str,
    entity_type: str,
    attribute_name: str,
    value: Any,
    user_id: str,
) -> EncryptedAttribute:
    """Encrypt and store an attribute for an entity."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        cipher_text, iv, salt = encrypt_value(value, user_id, campaign_id)

        existing = session.query(EncryptedAttribute).filter(
            EncryptedAttribute.entity_id == entity_id,
            EncryptedAttribute.attribute_name == attribute_name,
        ).first()

        if existing:
            existing.encrypted_value = cipher_text
            existing.iv = iv
            # Note: salt stays the same so old keys still decrypt
        else:
            existing = EncryptedAttribute(
                campaign_id=campaign_id,
                entity_id=entity_id,
                entity_type=entity_type,
                attribute_name=attribute_name,
                encrypted_value=cipher_text,
                iv=iv,
                user_id=user_id,
            )
            session.add(existing)

        session.commit()
        session.refresh(existing)
        return existing
    finally:
        session.close()


def decrypt_attribute(
    campaign_id: str,
    entity_id: str,
    attribute_name: str,
    user_id: str,
) -> Optional[Any]:
    """Decrypt an encrypted attribute. Returns None if not found or decryption fails."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        enc = session.query(EncryptedAttribute).filter(
            EncryptedAttribute.entity_id == entity_id,
            EncryptedAttribute.attribute_name == attribute_name,
        ).first()

        if not enc:
            return None

        try:
            # Try to decrypt with the requested user's derived key
            # If it fails, return None (user doesn't have the right key/permissions)
            return decrypt_value(enc.encrypted_value, enc.iv, "", user_id, campaign_id)
        except Exception:
            return None
    finally:
        session.close()


def get_encrypted_attribute_metadata(campaign_id: str, entity_id: str) -> list[dict]:
    """Get metadata about encrypted attributes for an entity (without decryption)."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        attrs = session.query(EncryptedAttribute).filter(
            EncryptedAttribute.entity_id == entity_id,
        ).all()

        return [
            {
                "attribute_name": attr.attribute_name,
                "created_at": attr.created_at,
                "created_by": attr.created_by,
                "entity_type": attr.entity_type,
            }
            for attr in attrs
        ]
    finally:
        session.close()


def is_sensitive_field(entity_type: str, field_name: str) -> bool:
    """Check if a field should be encrypted by default."""
    return field_name in SENSITIVE_FIELDS.get(entity_type, [])


def get_encrypted_fields_for_entity(campaign_id: str, entity_id: str) -> list[str]:
    """Get list of encrypted fields for a specific entity."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        encrypted = session.query(EncryptedAttribute).filter(
            EncryptedAttribute.entity_id == entity_id
        ).all()
        return [enc.attribute_name for enc in encrypted]
    finally:
        session.close()


def get_sensitive_fields_for_type(entity_type: str) -> list[str]:
    """Get list of potentially sensitive fields for an entity type."""
    return SENSITIVE_FIELDS.get(entity_type, [])
