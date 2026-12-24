"""Tests for database configuration."""

from urllib.parse import quote

import pytest
from pydantic import SecretStr
from sqlalchemy import make_url

from appkit_commons.database.configuration import DatabaseConfig
from appkit_commons.testing import TEST_PASSWORD

_ENCODED_PASSWORD = quote(TEST_PASSWORD, safe="")


class TestDatabaseConfig:
    """Test suite for DatabaseConfig."""

    def test_database_config_defaults(self) -> None:
        """DatabaseConfig uses sensible defaults."""
        # Act
        config = DatabaseConfig(
            password=SecretStr(TEST_PASSWORD),
            encryption_key=SecretStr("test_key"),
        )

        # Assert
        assert config.type == "postgresql"
        assert config.username == "postgres"
        assert config.host == "localhost"
        assert config.port == 5432
        assert config.name == "postgres"
        assert config.pool_size == 10
        assert config.max_overflow == 30
        assert config.pool_recycle == 1800
        assert config.echo is False
        assert config.testing is False
        assert config.ssl_mode == "disable"

    def test_sqlite_url_generation(self) -> None:
        """DatabaseConfig generates correct SQLite URL."""
        # Act
        config = DatabaseConfig(
            type="sqlite",
            name="test.db",
            password=SecretStr(""),
            encryption_key=SecretStr(""),
        )

        # Assert
        assert config.url == "sqlite:///test.db"

    def test_postgresql_url_generation_basic(self) -> None:
        """DatabaseConfig generates correct PostgreSQL URL."""
        # Act
        config = DatabaseConfig(
            type="postgresql",
            username="testuser",
            password=SecretStr(TEST_PASSWORD),
            host="localhost",
            port=5432,
            name="testdb",
            encryption_key=SecretStr(""),
        )

        # Assert
        assert config.url == (
            f"postgresql+psycopg://testuser:{_ENCODED_PASSWORD}@localhost:5432/testdb"
        )

    def test_postgresql_url_with_special_char_password(self) -> None:
        """DatabaseConfig properly escapes special characters in password."""
        # Act
        config = DatabaseConfig(
            type="postgresql",
            username="testuser",
            password=SecretStr("pass@word#123"),
            host="localhost",
            port=5432,
            name="testdb",
            encryption_key=SecretStr(""),
        )

        # Assert
        # @ and # should be URL encoded
        assert "pass%40word%23123" in config.url

    def test_postgresql_url_with_ssl_mode_require(self) -> None:
        """DatabaseConfig includes SSL mode in PostgreSQL URL when specified."""
        # Act
        config = DatabaseConfig(
            type="postgresql",
            username="testuser",
            password=SecretStr(TEST_PASSWORD),
            host="localhost",
            port=5432,
            name="testdb",
            encryption_key=SecretStr(""),
            ssl_mode="require",
        )

        # Assert
        assert config.url == (
            f"postgresql+psycopg://testuser:{_ENCODED_PASSWORD}@localhost:5432/testdb?sslmode=require"  # noqa: E501
        )

    def test_postgresql_url_with_ssl_mode_verify_full(self) -> None:
        """DatabaseConfig includes verify-full SSL mode in URL."""
        # Act
        config = DatabaseConfig(
            type="postgresql",
            username="testuser",
            password=SecretStr(TEST_PASSWORD),
            host="pg.example.com",
            port=5432,
            name="mydb",
            encryption_key=SecretStr(""),
            ssl_mode="verify-full",
        )

        # Assert
        assert config.url == (
            f"postgresql+psycopg://testuser:{_ENCODED_PASSWORD}@pg.example.com:5432/mydb?sslmode=verify-full"  # noqa: E501
        )

    def test_postgresql_url_with_ssl_mode_disable(self) -> None:
        """DatabaseConfig does not include SSL mode when disabled."""
        # Act
        config = DatabaseConfig(
            type="postgresql",
            username="testuser",
            password=SecretStr(TEST_PASSWORD),
            host="localhost",
            port=5432,
            name="testdb",
            encryption_key=SecretStr(""),
            ssl_mode="disable",
        )

        # Assert
        assert "sslmode" not in config.url

    def test_postgresql_url_with_custom_port(self) -> None:
        """DatabaseConfig uses custom port in URL."""
        # Act
        config = DatabaseConfig(
            type="postgresql",
            username="testuser",
            password=SecretStr(TEST_PASSWORD),
            host="db.example.com",
            port=5433,
            name="mydb",
            encryption_key=SecretStr(""),
        )

        # Assert
        assert "5433" in config.url

    def test_unsupported_database_type_raises_error(self) -> None:
        """DatabaseConfig raises ValueError for unsupported database type."""
        # Act & Assert
        config = DatabaseConfig(
            type="mysql",
            password=SecretStr(""),
            encryption_key=SecretStr(""),
        )
        with pytest.raises(ValueError, match="Unsupported database type"):
            _ = config.url

    def test_password_encapsulation(self) -> None:
        """DatabaseConfig stores password as SecretStr."""
        # Act
        config = DatabaseConfig(
            password=SecretStr(TEST_PASSWORD),
            encryption_key=SecretStr(""),
        )

        # Assert
        assert config.password.get_secret_value() == TEST_PASSWORD

    def test_encryption_key_encapsulation(self) -> None:
        """DatabaseConfig stores encryption_key as SecretStr."""
        # Act
        key_value = "encryption_secret"
        config = DatabaseConfig(
            password=SecretStr(""),
            encryption_key=SecretStr(key_value),
        )

        # Assert
        assert config.encryption_key.get_secret_value() == key_value

    def test_database_config_custom_values(self) -> None:
        """DatabaseConfig accepts custom configuration values."""
        # Act
        config = DatabaseConfig(
            type="postgresql",
            username="custom_user",
            password=SecretStr("custom_pass"),
            host="custom.host",
            port=5433,
            name="custom_db",
            encryption_key=SecretStr("custom_key"),
            pool_size=20,
            max_overflow=50,
            pool_recycle=3600,
            echo=True,
            testing=True,
            ssl_mode="require",
        )

        # Assert
        assert config.username == "custom_user"
        assert config.host == "custom.host"
        assert config.port == 5433
        assert config.name == "custom_db"
        assert config.pool_size == 20
        assert config.max_overflow == 50
        assert config.pool_recycle == 3600
        assert config.echo is True
        assert config.testing is True
        assert config.ssl_mode == "require"

    def test_postgresql_url_with_special_username(self) -> None:
        """DatabaseConfig handles special characters in username."""
        # Act
        config = DatabaseConfig(
            type="postgresql",
            username="user@domain",
            password=SecretStr("pass"),
            host="localhost",
            port=5432,
            name="testdb",
            encryption_key=SecretStr(""),
        )

        # Assert - The URL should be properly formed
        assert "postgresql+psycopg://" in config.url

    def test_postgresql_url_with_empty_password(self) -> None:
        """DatabaseConfig handles empty password correctly."""
        # Act
        config = DatabaseConfig(
            type="postgresql",
            username="testuser",
            password=SecretStr(""),
            host="localhost",
            port=5432,
            name="testdb",
            encryption_key=SecretStr(""),
        )

        # Assert
        assert "testuser:@localhost" in config.url

    def test_sqlite_url_with_path(self, tmp_path) -> None:
        """DatabaseConfig handles SQLite with path."""
        # Act
        db_path = str(tmp_path / "database.db")
        config = DatabaseConfig(
            type="sqlite",
            name=db_path,
            password=SecretStr(""),
            encryption_key=SecretStr(""),
        )

        # Assert
        assert config.url == f"sqlite:///{db_path}"


class TestListenUrl:
    """The connection for LISTEN can bypass a connection pooler."""

    @pytest.mark.parametrize("listen_host", [None, ""])
    def test_defaults_to_url(self, listen_host: str | None) -> None:
        """Without listen_host the schedulers use the normal URL."""
        config = DatabaseConfig(
            host="db.example.com",
            password=SecretStr(TEST_PASSWORD),
            listen_host=listen_host,
        )

        assert config.listen_url == config.url

    def test_replaces_only_the_host(self) -> None:
        """listen_host keeps login, port, name and SSL mode, and leaves url alone."""
        config = DatabaseConfig(
            username="testuser",
            password=SecretStr("p@ss:w/rd"),
            host="db-pooler.example.com",
            port=6543,
            name="testdb",
            ssl_mode="require",
            listen_host="db.example.com",
        )

        url = make_url(config.listen_url)
        assert url == make_url(config.url).set(host="db.example.com")
        assert url.password == "p@ss:w/rd"  # noqa: S105
        assert url.query == {"sslmode": "require"}
        assert "@db-pooler.example.com:6543/" in config.url

    def test_applies_to_url_override(self) -> None:
        """listen_host also replaces the host of an explicit URL."""
        config = DatabaseConfig(
            url="postgresql+psycopg://u:p@db-pooler.example.com/testdb",
            listen_host="db.example.com",
        )

        assert config.listen_url == "postgresql+psycopg://u:p@db.example.com/testdb"

    def test_ignored_for_sqlite(self) -> None:
        """SQLite has no host to replace."""
        config = DatabaseConfig(
            type="sqlite", name="test.db", listen_host="db.example.com"
        )

        assert config.listen_url == "sqlite:///test.db"

    def test_not_part_of_the_dump(self) -> None:
        """listen_url holds the password, so it stays out of dumps and repr."""
        config = DatabaseConfig(
            password=SecretStr(TEST_PASSWORD), listen_host="db.example.com"
        )

        assert "listen_url" not in config.model_dump()
        assert "listen_url" not in repr(config)
