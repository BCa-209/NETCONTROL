"""Configuración del backend mediante variables de entorno."""

from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Parámetros de configuración de la API NETCONTROL."""

    app_name: str = "NETCONTROL"
    app_env: str = "development"
    log_level: str = "INFO"
    controller_rest_url: str = "http://controller:8080"
    controller_rest_urls: str = ""
    controller_timeout_seconds: float = 3.0

    def get_controller_urls(self) -> List[str]:
        if self.controller_rest_urls.strip():
            urls = [u.strip().rstrip("/") for u in self.controller_rest_urls.split(",") if u.strip()]
            if urls:
                return urls
        return [self.controller_rest_url.rstrip("/")]

    # Persistencia SQLite
    database_path: str = "/app/data/netcontrol.db"

    # Autenticación y RBAC (inyectados por .env)
    jwt_secret: str = "netcontrol-dev-secret-change-me"
    jwt_expire_minutes: int = 60
    admin_username: str = "admin"
    admin_password: str = "admin123"
    observer_username: str = "observer"
    observer_password: str = "observer123"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
