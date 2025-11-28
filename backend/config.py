import os
import json
from typing import List, Optional
from pydantic import validator
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv()

class Settings(BaseSettings):
    APP_NAME: str = "Pair Programming - Backend"
    APP_VERSION: str = "1.0.0"
    ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "your-secret-key-here"
    
    API_PREFIX: str = "/api/v1"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    
    CORS_ORIGINS: Optional[str] = None  

    # Database Settings
    POSTGRES_SERVER: str = "localhost"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "pair_programming"
    POSTGRES_PORT: str = "5432"

    DATABASE_URI: Optional[str] = None

    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT: int = 30
    DB_POOL_RECYCLE: int = 1800  
    
    WS_MAX_CONNECTIONS: int = 100
    WS_PING_INTERVAL: float = 30.0  
    WS_PING_TIMEOUT: float = 30.0   
    
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/app.log"

    @validator("DATABASE_URI", pre=True)
    def assemble_db_connection(cls, v: Optional[str], values: dict) -> Optional[str]:
        # If DATABASE_URI provided directly (from env), use it (strip whitespace)
        if isinstance(v, str) and v.strip():
            return v.strip()

        # Some deployments set DATABASE_URL — respect that as well (strip whitespace)
        db_url = os.getenv("DATABASE_URL") or os.getenv("DATABASE_URI")
        if db_url and isinstance(db_url, str) and db_url.strip():
            return db_url.strip()

        # Otherwise build from POSTGRES_* values
        user = values.get("POSTGRES_USER") or os.getenv("POSTGRES_USER", "postgres")
        password = values.get("POSTGRES_PASSWORD") or os.getenv("POSTGRES_PASSWORD", "postgres")
        server = values.get("POSTGRES_SERVER") or os.getenv("POSTGRES_SERVER", "localhost")
        port = values.get("POSTGRES_PORT") or os.getenv("POSTGRES_PORT", "5432")
        db = values.get("POSTGRES_DB") or os.getenv("POSTGRES_DB", "pair_programming")

        return f"postgresql://{user}:{password}@{server}:{port}/{db}"

    class Config:
        case_sensitive = True
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

    @property
    def cors_origins_list(self) -> List[str]:
        """
        Return a list of origins. Acceptable env forms:
        - JSON list: ["http://a", "http://b"]
        - CSV: http://a,http://b
        - Empty or missing -> returns sensible defaults
        """
        raw = self.CORS_ORIGINS
        if raw is None:
            raw = os.getenv("CORS_ORIGINS")

        if raw is None:
            return ["http://localhost:3000", "http://127.0.0.1:3000"]

        if not isinstance(raw, str):
            try:
                return [str(x) for x in list(raw)]
            except Exception:
                return []

        raw = raw.strip()
        if raw == "":
            return []

        if raw.startswith("["):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(x).strip() for x in parsed if str(x).strip()]
            except Exception:
                pass

        return [item.strip() for item in raw.split(",") if item.strip()]

settings = Settings()
