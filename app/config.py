# app/config.py
from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql://user:password@localhost:5432/aap_db"
    
    # Keycloak
    KEYCLOAK_SERVER_URL: str = "http://localhost:8080"
    KEYCLOAK_REALM: str = "aap-portal"
    KEYCLOAK_CLIENT_ID: str = "aap-backend"
    KEYCLOAK_CLIENT_SECRET: str = ""
    
    # AAP
    AAP_URL: str = "https://aap.example.com"
    AAP_USER: str = "admin"
    AAP_PASSWORD: str = "password"
    AAP_VERIFY_SSL: bool = False
    AAP_MOCK_MODE: bool = True
    
    # JWT
    JWT_ALGORITHM: str = "RS256"
    
    class Config:
        env_file = ".env"

@lru_cache()
def get_settings():
    return Settings()