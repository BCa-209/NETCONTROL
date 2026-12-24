"""Configuración del backend mediante variables de entorno."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Parámetros de configuración de la API NETCONTROL."""

    app_name: str = "NETCONTROL"
    app_env: str = "development"
    log_level: str = "INFO"
    controller_rest_url: str = "http://controller:8080"
    controller_timeout_seconds: float = 3.0

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
