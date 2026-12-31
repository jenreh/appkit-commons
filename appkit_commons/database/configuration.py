from typing import Annotated, Literal
from urllib.parse import quote

from pydantic import Field, SecretStr, computed_field
from pydantic_settings import SettingsConfigDict
from sqlalchemy import make_url

from appkit_commons.configuration.base import BaseConfig


class DatabaseConfig(BaseConfig):
    model_config = SettingsConfigDict(
        env_prefix="app_database_",
        env_file=".env",
        populate_by_name=True,
    )

    type: str = "postgresql"
    username: str = "postgres"
    password: SecretStr = SecretStr("postgres")
    host: str = "localhost"
    port: int = 5432
    # Direct server host for LISTEN, if host is a transaction-mode pooler.
    listen_host: str | None = None
    name: str = "postgres"
    encryption_key: SecretStr = SecretStr("")
    pool_size: int = 10
    max_overflow: int = 30
    pool_recycle: int = 1800  # seconds, recycle connections to prevent stale SSL
    echo: bool = False
    # Schemas in which PostgreSQL looks for tables, e.g. ["public", "myapp"].
    search_path: list[Annotated[str, Field(pattern=r"^[a-z_][a-z0-9_]*$")]] | None = (
        None
    )
    testing: bool = False
    url_override: str | None = Field(
        default=None,
        validation_alias="url",
        serialization_alias="url_override",
    )
    # SSL mode: disable, allow, prefer, require, verify-ca, verify-full
    ssl_mode: Literal[
        "disable", "allow", "prefer", "require", "verify-ca", "verify-full"
    ] = "disable"

    @computed_field(repr=False)
    @property
    def url(self) -> str:
        if self.url_override is not None:
            return self.url_override
        if self.type == "sqlite":
            return f"sqlite:///{self.name}"

        if self.type == "postgresql":
            # URL encode the password to handle special characters
            encoded_password = quote(self.password.get_secret_value(), safe="")
            base_url = (
                f"postgresql+psycopg://{self.username}:{encoded_password}"
                f"@{self.host}:{self.port}/{self.name}"
            )

            # Add SSL parameters if specified
            if self.ssl_mode != "disable":
                base_url += f"?sslmode={self.ssl_mode}"

            return base_url

        raise ValueError(f"Unsupported database type: {self.type}")

    @property
    def listen_url(self) -> str:
        """URL for connections that use LISTEN, which poolers do not support."""
        if not self.listen_host or self.type == "sqlite":
            return self.url
        return (
            make_url(self.url)
            .set(host=self.listen_host)
            .render_as_string(hide_password=False)
        )
