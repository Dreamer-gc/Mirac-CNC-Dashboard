"""
backend/config.py — Standalone Configuration for Mirac CNC Dashboard
"""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # OPC UA
    MIRAC_OPCUA_URL: str = "opc.tcp://10.10.14.102:4840"
    OPCUA_NAMESPACE: int = 4  # ns=4

    # Simulation mode (set SIMULATE=true to run without real machine)
    SIMULATE: bool = False

    # Auth (optional — leave empty to skip auth for hackathon)
    API_KEY: str = ""
    START_KEY: str = ""

    # FastAPI
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # PostgreSQL Database
    DB_NAME: str = "python"
    DB_USER: str = "postgres"
    DB_PASSWORD: str = "Dre@m296"
    DB_HOST: str = "localhost"
    DB_PORT: str = "5432"

    # Whisper model size: tiny | base | small | medium | large
    WHISPER_MODEL: str = "base"


settings = Settings()
