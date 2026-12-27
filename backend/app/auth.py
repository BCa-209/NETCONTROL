"""Autenticación JWT (access + refresh) y control de acceso basado en roles (RBAC)."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, Tuple

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings
from app.users import UserAccount, user_store, verify_password

ALGORITHM = "HS256"
VALID_ROLES = {"administrador", "operador", "observador"}
POLICY_WRITER_ROLES = {"administrador", "operador"}
REFRESH_EXPIRE_DAYS = 7

bearer_scheme = HTTPBearer(auto_error=False)


def authenticate_user(username: str, password: str) -> Optional[UserAccount]:
    account = user_store.get_user(username)
    if account is None or not account.active:
        return None
    if not verify_password(password, account.password_hash):
        return None
    return account


def create_access_token(username: str, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": username,
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def create_refresh_token(username: str) -> Tuple[str, str, datetime]:
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=REFRESH_EXPIRE_DAYS)
    jti = uuid.uuid4().hex
    payload = {
        "sub": username,
        "jti": jti,
        "type": "refresh",
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)
    user_store.store_refresh_token(jti=jti, username=username, expires_at=expires_at)
    return token, jti, expires_at


def decode_refresh_token(token: str) -> Tuple[str, str]:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
        if payload.get("type") != "refresh":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Tipo de token inválido")
        username = payload.get("sub")
        jti = payload.get("jti")
        if not username or not jti or not user_store.is_refresh_valid(jti):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token revocado o inválido",
            )
        return username, jti
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Refresh token inválido o expirado: {exc}",
        ) from exc


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Dict[str, str]:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Se requiere autenticación con token Bearer",
        )
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret,
            algorithms=[ALGORITHM],
        )
        if payload.get("type", "access") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token de acceso inválido",
            )
        username = payload.get("sub")
        role = payload.get("role")
        if not username or role not in VALID_ROLES:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token inválido",
            )
        account = user_store.get_user(username)
        if account is None or not account.active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Usuario deshabilitado o inexistente",
            )
        return {"username": account.username, "role": account.role}
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token inválido o expirado: {exc}",
        ) from exc


def require_policy_writer(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, str]:
    if user["role"] not in POLICY_WRITER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acceso denegado: se requiere rol administrador u operador",
        )
    return user


def require_admin(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, str]:
    if user["role"] != "administrador":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acceso denegado: se requiere rol administrador",
        )
    return user
