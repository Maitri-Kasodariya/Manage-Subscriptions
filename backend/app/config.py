from functools import lru_cache
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_name: str = "Manage Subscriptions API"
    app_env: str = "local"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    db_host: str = "localhost"
    db_port: int = 1433
    db_name: str = "MY_DATABASE"
    db_user: str = ""
    db_password: str = ""
    db_driver: str = "ODBC Driver 18 for SQL Server"
    db_encrypt: bool = False
    db_trust_server_certificate: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def sqlalchemy_url(self) -> str:
        server = self.db_host
        if self.db_port and "\\" not in server:
            server = f"{server},{self.db_port}"

        parts = [
            f"DRIVER={{{self.db_driver}}}",
            f"SERVER={server}",
            f"DATABASE={self.db_name}",
            "TrustServerCertificate=yes" if self.db_trust_server_certificate else "TrustServerCertificate=no",
        ]

        if "18" in self.db_driver:
            parts.append("Encrypt=yes" if self.db_encrypt else "Encrypt=no")

        if self.db_user and self.db_password:
            parts.extend(
                [
                    f"UID={self.db_user}",
                    f"PWD={self.db_password}",
                ]
            )
        else:
            parts.append("Trusted_Connection=yes")

        connection_string = ";".join(parts)
        return f"mssql+pyodbc:///?odbc_connect={quote_plus(connection_string)}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
