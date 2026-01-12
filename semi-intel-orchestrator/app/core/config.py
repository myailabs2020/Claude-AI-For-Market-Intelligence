from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import PostgresDsn, computed_field
from typing import Optional
from app.core.secrets import SecretsManager

class Settings(BaseSettings):
    APP_NAME: str = "Semi-Intel Orchestrator"
    APP_ENV: str = "local"
    API_V1_STR: str = "/api/v1"
    
    # AWS Configuration
    AWS_REGION: str = "us-east-1"
    AWS_SECRET_NAME: str = "semi-intel-platform-secrets"

    # Database (Defaults to local for dev)
    POSTGRES_SERVER: str = "localhost"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "password"
    POSTGRES_DB: str = "semi_intel_db"

    REDIS_URL: str = "redis://redis:6379/0"

    # AI Keys (Loaded at runtime)
    ANTHROPIC_API_KEY: Optional[str] = None

    @computed_field
    def SQLALCHEMY_DATABASE_URI(self) -> str:
        return str(PostgresDsn.build(
            scheme="postgresql+asyncpg",
            username=self.POSTGRES_USER,
            password=self.POSTGRES_PASSWORD,
            host=self.POSTGRES_SERVER,
            path=self.POSTGRES_DB,
        ))

    def load_cloud_secrets(self):
        """Injects AWS secrets into the settings instance"""
        if self.APP_ENV != "local":
            manager = SecretsManager(self.AWS_REGION)
            secrets = manager.get_secret(self.AWS_SECRET_NAME)
            
            self.ANTHROPIC_API_KEY = secrets.get("ANTHROPIC_API_KEY")
            self.POSTGRES_PASSWORD = secrets.get("DB_PASSWORD", self.POSTGRES_PASSWORD)

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True)

settings = Settings()
settings.load_cloud_secrets() 