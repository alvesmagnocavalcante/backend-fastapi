# app/config.py
from pydantic_settings import BaseSettings
from typing import List
import os


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/aap_portal"
    
    # Keycloak
    KEYCLOAK_SERVER_URL: str = "http://localhost:8080"
    KEYCLOAK_REALM: str = "aap-portal"
    KEYCLOAK_CLIENT_ID: str = "aap-backend"
    KEYCLOAK_CLIENT_SECRET: str = ""
    
    # AAP
    AAP_URL: str = "https://aap.example.com"
    AAP_USER: str = "admin"
    AAP_PASSWORD: str = ""
    AAP_VERIFY_SSL: bool = False
    AAP_MOCK_MODE: bool = True
    
    # Security
    SECRET_KEY: str = "change-this-secret-key"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:8501",
    ]
    
    # App
    APP_NAME: str = "AAP Approval Portal"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = True
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()