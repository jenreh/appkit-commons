"""Package-specific fixtures for appkit-commons tests."""

import os
import uuid
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
import yaml
from faker import Faker
from sqlalchemy import URL, create_engine
from sqlalchemy.pool import NullPool

from appkit_commons.testing import TEST_PASSWORD

pytest_plugins = ["appkit_commons.testing"]


# ============================================================================
# PostgreSQL
# ============================================================================


@pytest.fixture(scope="session")
def postgres_database() -> Generator[URL]:
    """An empty database for this run, on the server of `TEST_POSTGRES_URL`."""
    server = os.environ.get("TEST_POSTGRES_URL")
    if not server:
        pytest.skip("TEST_POSTGRES_URL is not set")
    name = f"commons_test_{uuid.uuid4().hex}"
    admin = create_engine(server, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    with admin.connect() as connection:
        connection.exec_driver_sql(f"CREATE DATABASE {name}")
    yield admin.url.set(database=name)
    with admin.connect() as connection:
        connection.exec_driver_sql(f"DROP DATABASE {name} WITH (FORCE)")


@pytest.fixture
def postgres_url(postgres_database: URL) -> str:
    """The URL of a database without the schemas that the tests create."""
    engine = create_engine(postgres_database, poolclass=NullPool)
    with engine.begin() as connection:
        # Pooled connections of the last test would block the DROP.
        connection.exec_driver_sql(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = current_database() AND pid <> pg_backend_pid()"
        )
        connection.exec_driver_sql(
            "DROP SCHEMA IF EXISTS config, vault, evernote CASCADE"
        )
    return postgres_database.render_as_string(hide_password=False)


# ============================================================================
# Configuration Fixtures
# ============================================================================


@pytest.fixture
def temp_yaml_file(tmp_path: Path) -> Generator[Path]:
    """Create a temporary YAML file for testing configuration loading."""

    def _create_yaml(data: dict[str, Any]) -> Path:
        yaml_file = tmp_path / "test_config.yaml"
        with yaml_file.open("w") as f:
            yaml.dump(data, f)
        return yaml_file

    return _create_yaml


@pytest.fixture
def sample_yaml_config(tmp_path: Path) -> Path:
    """Create a sample YAML config file."""
    config_data = {
        "environment": "test",
        "app_name": "test-app",
        "version": "1.0.0",
        "database": {
            "host": "localhost",
            "port": 5432,
            "user": "test_user",
            "password": TEST_PASSWORD,
            "database": "test_db",
        },
        "logging": {
            "level": "INFO",
            "format": "json",
        },
    }

    yaml_file = tmp_path / "config.yaml"
    with yaml_file.open("w") as f:
        yaml.dump(config_data, f)

    return yaml_file


# ============================================================================
# Entity Factories
# ============================================================================


@pytest.fixture
def create_test_entity(faker_instance: Faker) -> callable:
    """Factory for creating test entities with fake data."""

    def _factory(model_class: type, **overrides: Any) -> Any:
        """Create an instance of model_class with fake data.

        Args:
            model_class: The model class to instantiate
            **overrides: Override specific fields

        Returns:
            Instance of model_class with fake/overridden data
        """
        # This is a generic factory - specific packages will extend this
        fake_data = {
            "name": faker_instance.name(),
            "email": faker_instance.email(),
            "description": faker_instance.text(max_nb_chars=200),
            "url": faker_instance.url(),
        }

        # Override with provided values
        fake_data.update(overrides)

        # Filter to only fields that exist in the model
        if hasattr(model_class, "__annotations__"):
            valid_fields = {
                k: v for k, v in fake_data.items() if k in model_class.__annotations__
            }
            return model_class(**valid_fields)

        return model_class(**fake_data)

    return _factory
