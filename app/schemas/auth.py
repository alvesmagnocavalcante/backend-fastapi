# app/schemas/auth.py
from pydantic import BaseModel
from typing import Optional, List


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    expires_in: int
    token_type: str = "Bearer"
    username: str


class RefreshRequest(BaseModel):
    refresh_token: str


class UserInfo(BaseModel):
    username: str
    email: Optional[str] = None
    tenant_id: str
    realm: str
    roles: List[str] = []


class TenantInfo(BaseModel):
    tenant_id: str
    username: str
    email: Optional[str] = None
    realm: str
    client_id: Optional[str] = None
    roles: List[str] = []