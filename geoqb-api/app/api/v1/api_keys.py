"""API key management for agents and scripts."""

import uuid
from datetime import datetime, timedelta
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import generate_api_key, get_current_active_user, hash_api_key
from app.database import get_db
from app.models import APIKey, User
from app.schemas import APIKeyCreate, APIKeyCreated, APIKeyResponse

router = APIRouter(prefix="/api-keys", tags=["api-keys"])


@router.post("", response_model=APIKeyCreated, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    data: APIKeyCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Create an API key.

    The key acts as the user who created it and shares that user's quota.
    The secret is returned once and cannot be read again.
    """
    key = generate_api_key()
    expires_at = None
    if data.expires_in_days is not None:
        expires_at = datetime.utcnow() + timedelta(days=data.expires_in_days)

    record = APIKey(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        key_hash=hash_api_key(key),
        name=data.name,
        expires_at=expires_at,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return APIKeyCreated(
        id=record.id,
        name=record.name,
        is_active=record.is_active,
        last_used_at=record.last_used_at,
        created_at=record.created_at,
        expires_at=record.expires_at,
        key=key,
    )


@router.get("", response_model=List[APIKeyResponse])
async def list_api_keys(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """List the current user's API keys, without secrets."""
    return db.query(APIKey).filter(APIKey.user_id == current_user.id).all()


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_api_key(
    key_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Revoke an API key. It stops working immediately."""
    record = (
        db.query(APIKey)
        .filter(APIKey.id == key_id, APIKey.user_id == current_user.id)
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="API key not found"
        )
    db.delete(record)
    db.commit()
    return None
