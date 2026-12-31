"""Settings in PostgreSQL: one row per part and version, the newest one counts."""

import os
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Column,
    Connection,
    DateTime,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    func,
    insert,
    make_url,
    select,
)
from sqlalchemy.dialects.postgresql import JSONB, distinct_on
from sqlalchemy.exc import (
    ArgumentError,
    IntegrityError,
    OperationalError,
    ProgrammingError,
)
from sqlalchemy.pool import NullPool
from sqlalchemy.schema import CreateSchema

from appkit_commons.configuration.parts import CONFIG_DATABASE_URL_ENV, SettingsError

SCHEMA = "config"

_settings = Table(
    "settings",
    MetaData(schema=SCHEMA),
    Column("part", String(32), primary_key=True),
    Column("version", Integer, primary_key=True, autoincrement=False),
    Column("data", JSONB, nullable=False),
    Column("author", String(200), nullable=False),
    Column(
        "saved_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    ),
)


class ConfigStoreError(SettingsError):
    """The configuration store cannot be used."""


class VersionConflictError(ConfigStoreError):
    """Somebody else saved the part in the meantime."""


@dataclass(frozen=True)
class StoredVersion:
    version: int
    data: dict[str, Any]
    author: str
    saved_at: datetime


class ConfigStore:
    def __init__(self, url: str) -> None:
        try:
            parsed = make_url(url)
        except ArgumentError:
            parsed = None
        if parsed is None or parsed.get_backend_name() != "postgresql":
            # Never repeat the URL, it can contain a password.
            raise ConfigStoreError(f"{CONFIG_DATABASE_URL_ENV} is no PostgreSQL URL.")
        self._engine = create_engine(
            parsed.set(drivername="postgresql+psycopg"),
            poolclass=NullPool,
            hide_parameters=True,
        )

    def prepare(self) -> None:
        """Create the schema and the table, unless they exist."""
        with self._connect() as connection:
            connection.execute(CreateSchema(SCHEMA, if_not_exists=True))
            _settings.create(connection, checkfirst=True)

    def newest(self) -> dict[str, dict[str, Any]]:
        """The current settings of every part."""
        query = (
            select(_settings.c.part, _settings.c.data)
            .ext(distinct_on(_settings.c.part))
            .order_by(_settings.c.part, _settings.c.version.desc())
        )
        with self._connect() as connection:
            return {row.part: row.data for row in connection.execute(query)}

    def history(self, part: str) -> list[StoredVersion]:
        """All versions of a part, the newest first."""
        columns = _settings.c
        query = (
            select(columns.version, columns.data, columns.author, columns.saved_at)
            .where(columns.part == part)
            .order_by(columns.version.desc())
        )
        with self._connect() as connection:
            return [StoredVersion(*row) for row in connection.execute(query)]

    def save(
        self, part: str, data: Mapping[str, Any], *, author: str, based_on: int
    ) -> int:
        """Store a new version and return its number.

        Raises:
            VersionConflictError: If `based_on` is not the newest version.
        """
        newest = select(func.coalesce(func.max(_settings.c.version), 0)).where(
            _settings.c.part == part
        )
        row = {"part": part, "version": based_on + 1, "data": data, "author": author}
        conflict = VersionConflictError(
            f"The settings of '{part}' changed in the meantime. Look at the new "
            "version, then try again."
        )
        with self._connect() as connection:
            if connection.execute(newest).scalar_one() != based_on:
                raise conflict
            try:
                connection.execute(insert(_settings).values(row))
            except IntegrityError:
                raise conflict from None
        return based_on + 1

    @contextmanager
    def _connect(self) -> Iterator[Connection]:
        try:
            with self._engine.begin() as connection:
                yield connection
        except OperationalError as exc:
            raise ConfigStoreError(
                f"Cannot reach the configuration store: {exc.orig}"
            ) from None
        except ProgrammingError as exc:
            raise ConfigStoreError(
                "Cannot read the configuration store. If it is new, run "
                f"`appkit-config import` first. PostgreSQL says: {exc.orig}"
            ) from None


def open_config_store() -> ConfigStore:
    """The store at CONFIG_DATABASE_URL."""
    url = os.getenv(CONFIG_DATABASE_URL_ENV, "").strip()
    if not url:
        raise ConfigStoreError(
            f"Set {CONFIG_DATABASE_URL_ENV} to the PostgreSQL database that holds "
            "the settings."
        )
    return ConfigStore(url)
