"""The configuration store and the vault provider on a real PostgreSQL server."""

import sys
from pathlib import Path

import pytest
from appkit_vault.config import VaultSettings
from appkit_vault.factory import open_store
from appkit_vault.storage.secrets import SecretService
from sqlalchemy import create_engine, text

from appkit_commons.configuration import parts, secret_provider
from appkit_commons.configuration.secret_backends import (
    SecretNotFoundError,
    SecretStoreError,
)
from appkit_commons.configuration.secret_backends import postgres as provider
from appkit_commons.configuration.store import (
    ConfigStore,
    ConfigStoreError,
    VersionConflictError,
)
from appkit_commons.database.configuration import DatabaseConfig
from appkit_commons.database.session import _get_engine_kwargs
from appkit_commons.database.sessionmanager import AsyncSessionManager, SessionManager
from appkit_commons.registry import service_registry


@pytest.fixture
def store(postgres_url: str) -> ConfigStore:
    store = ConfigStore(postgres_url)
    store.prepare()
    return store


class TestStore:
    def test_newest_version_counts(self, store: ConfigStore) -> None:
        assert store.save("host", {"a": 1}, author="jens", based_on=0) == 1
        assert store.save("host", {"a": 2}, author="jens", based_on=1) == 2
        store.save("evernote", {"b": 1}, author="jens", based_on=0)

        assert store.newest() == {"host": {"a": 2}, "evernote": {"b": 1}}
        history = store.history("host")
        assert [entry.version for entry in history] == [2, 1]
        assert history[0].author == "jens"
        assert history[0].saved_at.tzinfo
        assert history[1].data == {"a": 1}

    @pytest.mark.parametrize("based_on", [0, 2])
    def test_save_on_another_version_is_refused(
        self, store: ConfigStore, based_on: int
    ) -> None:
        store.save("host", {"a": 1}, author="one", based_on=0)

        with pytest.raises(VersionConflictError, match="host"):
            store.save("host", {"a": 3}, author="two", based_on=based_on)

        assert store.newest() == {"host": {"a": 1}}

    def test_prepare_twice(self, store: ConfigStore) -> None:
        store.save("host", {"a": 1}, author="one", based_on=0)

        store.prepare()

        assert store.newest() == {"host": {"a": 1}}

    def test_reading_creates_nothing(self, postgres_url: str) -> None:
        with pytest.raises(ConfigStoreError, match="appkit-config import"):
            ConfigStore(postgres_url).newest()

        with create_engine(postgres_url).connect() as connection:
            found = connection.execute(text("SELECT to_regnamespace('config')"))
            assert found.scalar() is None

    def test_unreachable_server_without_the_password(self) -> None:
        url = "postgresql+psycopg://me:hidden-word@127.0.0.1:1/none"

        with pytest.raises(ConfigStoreError) as error:
            ConfigStore(url).newest()

        assert "hidden-word" not in str(error.value)

    def test_settings_find_the_store_through_the_environment(
        self,
        store: ConfigStore,
        postgres_url: str,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        store.save("host", {"a": 1}, author="one", based_on=0)
        monkeypatch.setenv("CONFIG_DATABASE_URL", postgres_url)

        assert parts.read_store() == {"host": {"a": 1}}

    def test_missing_address(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("CONFIG_DATABASE_URL", raising=False)

        with pytest.raises(ConfigStoreError, match="CONFIG_DATABASE_URL"):
            parts.read_store()


class TestVaultProvider:
    @pytest.fixture(autouse=True)
    def vault(
        self, postgres_url: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> SecretService:
        monkeypatch.setenv("SECRET_PROVIDER", "postgres")
        monkeypatch.setenv("VAULT_DATABASE_URL", postgres_url)
        monkeypatch.setenv("VAULT_PASSPHRASE", "a long test passphrase")
        monkeypatch.setenv("VAULT_KEYS_DIR", str(tmp_path / "keys"))
        monkeypatch.delenv("SECRET_NAMESPACE", raising=False)
        # Keep the vault.env of the developer out.
        monkeypatch.setitem(VaultSettings.model_config, "env_file", None)
        provider.open_vault.cache_clear()
        service = SecretService(*open_store(VaultSettings()))
        service.set("evernote-key", "own value")
        return service

    def test_get(self) -> None:
        assert secret_provider.get_secret("evernote-key") == "own value"
        assert parts.get_part_secret("evernote", "key") == "own value"

    def test_namespace(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("SECRET_NAMESPACE", "evernote")

        assert secret_provider.get_secret("key") == "own value"

    @pytest.mark.parametrize("name", ["missing", "not/a valid name"])
    def test_unknown_name(self, name: str) -> None:
        with pytest.raises(SecretNotFoundError, match=name):
            secret_provider.get_secret(name)

    def test_deleted_secret(self, vault: SecretService) -> None:
        vault.delete("evernote-key")

        with pytest.raises(SecretNotFoundError):
            secret_provider.get_secret("evernote-key")

    def test_wrong_passphrase(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("VAULT_PASSPHRASE", "another passphrase")

        with pytest.raises(SecretStoreError, match="passphrase is wrong"):
            secret_provider.get_secret("evernote-key")

    def test_missing_address(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("VAULT_DATABASE_URL")

        with pytest.raises(SecretStoreError, match="VAULT_DATABASE_URL"):
            secret_provider.get_secret("evernote-key")

    def test_missing_extra(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setitem(sys.modules, "appkit_vault.factory", None)

        with pytest.raises(SecretStoreError, match=r"appkit-commons\[vault\]"):
            secret_provider.get_secret("evernote-key")


class TestSearchPath:
    @pytest.fixture(autouse=True)
    def tables(self, postgres_url: str) -> None:
        with create_engine(postgres_url).begin() as connection:
            connection.execute(text("CREATE SCHEMA evernote"))
            connection.execute(text("CREATE TABLE evernote.notes (id int)"))

    def _kwargs(self, search_path: list[str] | None) -> dict:
        registry = service_registry()
        saved = registry.snapshot()
        registry.register_as(
            DatabaseConfig, DatabaseConfig(search_path=search_path, pool_size=1)
        )
        try:
            return _get_engine_kwargs()
        finally:
            registry.restore(saved)

    def test_default_is_unchanged(self, postgres_url: str) -> None:
        kwargs = self._kwargs(None)

        assert "options" not in kwargs["connect_args"]
        with SessionManager(postgres_url, kwargs).session() as session:
            found = session.execute(text("SELECT to_regclass('notes')")).scalar()
        assert found is None

    async def test_finds_tables_in_other_schemas(self, postgres_url: str) -> None:
        kwargs = self._kwargs(["public", "evernote"])
        query = text("SELECT count(*) FROM notes")

        with SessionManager(postgres_url, kwargs).session() as session:
            assert session.execute(query).scalar() == 0
        manager = AsyncSessionManager(postgres_url, kwargs)
        async with manager.session() as session:
            assert (await session.execute(query)).scalar() == 0
        await manager.close()

    @pytest.mark.parametrize("name", ["a b", "a,b", "a;", "", "A"])
    def test_only_plain_names(self, name: str) -> None:
        with pytest.raises(ValueError, match="search_path"):
            DatabaseConfig(search_path=[name])
