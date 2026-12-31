"""Read secrets from an appkit-vault in PostgreSQL, without a vault server."""

import os
from functools import lru_cache
from typing import Protocol

from appkit_commons.configuration.secret_backends.azure import azure_secret_name
from appkit_commons.configuration.secret_backends.base import (
    SecretNotFoundError,
    SecretStoreError,
)


class SecretReader(Protocol):
    def get(self, name: str) -> str: ...

    def names(self) -> list[str]: ...


@lru_cache(maxsize=1)
def open_vault() -> SecretReader:
    """The vault at VAULT_DATABASE_URL, opened once per process."""
    try:
        from appkit_vault.crypto.keyring import KeyringError  # noqa: PLC0415
        from appkit_vault.factory import open_reader  # noqa: PLC0415
        from appkit_vault.storage.database import StoreError  # noqa: PLC0415
    except ImportError as exc:
        raise SecretStoreError(
            "SECRET_PROVIDER=postgres needs the package extra 'appkit-commons[vault]'."
        ) from exc
    if not os.getenv("VAULT_DATABASE_URL", "").strip():
        raise SecretStoreError("SECRET_PROVIDER=postgres needs VAULT_DATABASE_URL.")
    try:
        return open_reader()
    except (StoreError, KeyringError) as exc:
        raise SecretStoreError(f"Cannot open the vault: {exc}") from exc


class PostgresVaultBackend:
    def __init__(self, reader: SecretReader, namespace: str | None = None) -> None:
        self._reader = reader
        self._namespace = namespace

    def get(self, name: str) -> str:
        from appkit_vault.storage.secrets import SecretError  # noqa: PLC0415

        full_name = azure_secret_name(name, self._namespace)
        try:
            value = self._reader.get(full_name)
        except SecretError as exc:
            raise SecretNotFoundError(
                f"Secret '{full_name}' not found in the vault"
            ) from exc
        if not value:
            raise SecretNotFoundError(f"Secret '{full_name}' is empty")
        return value
