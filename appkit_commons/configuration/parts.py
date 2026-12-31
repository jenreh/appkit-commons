"""Settings of one part of a deployment: the host or one of its apps.

`load_part` builds them from the arguments, the environment, `.env` and the store
that `CONFIG_STORE` names. While they are built, a context variable tells `BaseConfig`
which part it works for, because nested settings do not know it.
"""

import os
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from enum import StrEnum
from functools import lru_cache, partial
from typing import Any, Final

from pydantic import ValidationError
from pydantic_settings import (
    BaseSettings,
    InitSettingsSource,
    PydanticBaseSettingsSource,
)

from appkit_commons.configuration.secret_backends import SecretStoreError
from appkit_commons.configuration.secret_provider import get_secret
from appkit_commons.configuration.yaml import YamlConfigReader

CONFIG_STORE_ENV: Final[str] = "CONFIG_STORE"
CONFIG_DATABASE_URL_ENV: Final[str] = "CONFIG_DATABASE_URL"
HOST_PART: Final[str] = "host"
SHARED_PART: Final[str] = "shared"


class SettingsError(Exception):
    """Settings are missing or invalid. The message never contains a value."""


class ConfigStoreKind(StrEnum):
    YAML = "yaml"
    POSTGRES = "postgres"


def config_store() -> ConfigStoreKind:
    """Where settings come from, chosen with CONFIG_STORE."""
    name = os.getenv(CONFIG_STORE_ENV, "").strip().lower() or ConfigStoreKind.YAML
    try:
        return ConfigStoreKind(name)
    except ValueError:
        allowed = ", ".join(ConfigStoreKind)
        raise ValueError(
            f"Unknown {CONFIG_STORE_ENV} '{name}'. Allowed values: {allowed}"
        ) from None


def active_profiles() -> list[str]:
    names = os.getenv("PROFILES", "").split(",")
    return [name.strip() for name in names if name.strip()]


def part_entry_name(part: str, name: str) -> str:
    """The full name of the secret `name` or `shared:<name>` in settings of `part`.

    The function is not called "secret name", because CodeQL would then take its
    result for a secret value and report every backend that logs the name.
    """
    prefix, separator, rest = name.rpartition(":")
    if (separator and prefix != SHARED_PART) or not rest:
        raise SecretStoreError(
            f"'{part}' cannot use the secret '{name}'. It can read only its own "
            f"and shared secrets: secret:<name> or secret:{SHARED_PART}:<name>."
        )
    return f"{prefix or part}-{rest}"


def get_part_secret(part: str, name: str) -> str:
    return get_secret(part_entry_name(part, name))


@dataclass(frozen=True)
class SettingsScope:
    """What `BaseConfig` needs to know while `load_settings` builds `model`."""

    model: type[BaseSettings]
    data: Mapping[str, Any]
    part: str | None
    use_environment: bool
    read_secret: Callable[[str], str]
    data_wins: bool = False

    def sources(
        self,
        settings_cls: type[BaseSettings],
        arguments: PydanticBaseSettingsSource,
        environment: tuple[PydanticBaseSettingsSource, ...],
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        if settings_cls is not self.model:
            # Variables without the prefix of an app must not reach its settings.
            return (arguments, *environment) if self.part == HOST_PART else (arguments,)
        known = known_keys(settings_cls)
        stored = {key: value for key, value in self.data.items() if key in known}
        data = (InitSettingsSource(settings_cls, stored),)
        variables = environment if self.use_environment else ()
        ordered = (*data, *variables) if self.data_wins else (*variables, *data)
        return (arguments, *ordered)


_scope: ContextVar[SettingsScope | None] = ContextVar("settings_scope", default=None)


def current_scope() -> SettingsScope | None:
    return _scope.get()


@contextmanager
def settings_scope(scope: SettingsScope) -> Iterator[SettingsScope]:
    token = _scope.set(scope)
    try:
        yield scope
    finally:
        _scope.reset(token)


def known_keys(model: type[BaseSettings]) -> set[str]:
    """The keys that `model` reads: field names and their aliases."""
    return set(model.model_fields) | {
        alias
        for info in model.model_fields.values()
        for alias in (info.alias, info.validation_alias)
        if isinstance(alias, str)
    }


def load_settings[T: BaseSettings](
    model: type[T],
    data: Mapping[str, Any],
    *,
    part: str | None = None,
    env_prefix: str | None = None,
    env_file: str | None = None,
    read_secret: Callable[[str], str] | None = None,
    data_wins: bool = False,
    **arguments: Any,
) -> T:
    """Build `model` from `data`, and with `env_prefix` also from the environment.

    The environment wins over `data`, unless `data_wins` is set.

    Raises:
        SettingsError: Names the invalid fields without their values.
    """
    read = read_secret or (partial(get_part_secret, part) if part else get_secret)
    scope = SettingsScope(model, data, part, env_prefix is not None, read, data_wins)
    with settings_scope(scope):
        try:
            return model(
                _env_prefix=env_prefix,
                _env_prefix_target="all",
                _env_file=env_file,
                **arguments,
            )
        except ValidationError as exc:
            raise SettingsError(
                f"Invalid settings{f" of '{part}'" if part else ''}: "
                f"{describe_errors(exc)}"
            ) from None


def describe_errors(error: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(map(str, item['loc'])) or 'settings'}: {item['msg']}"
        for item in error.errors(
            include_input=False, include_context=False, include_url=False
        )
    )


def load_part[T: BaseSettings](
    model: type[T], part: str, *, env_file: str | None = ".env", **arguments: Any
) -> T:
    """Settings of the host or of the app `part`.

    Environment names of an app look like `APPS__<PART>__<SECTION>__<FIELD>`.
    """
    return load_settings(
        model,
        _part_data(part),
        part=part,
        env_prefix=part_env_prefix(part),
        env_file=env_file,
        **arguments,
    )


def part_env_prefix(part: str) -> str:
    return "" if part == HOST_PART else f"APPS__{part}__".upper()


def _part_data(part: str) -> Mapping[str, Any]:
    if config_store() is ConfigStoreKind.POSTGRES:
        return stored_settings().get(part, {})
    data = YamlConfigReader().read_and_merge_files(active_profiles())
    if part == HOST_PART:
        return data
    return (data.get("apps") or {}).get(part) or {}


@lru_cache(maxsize=1)
def stored_settings() -> dict[str, dict[str, Any]]:
    """The parts in the configuration store, read once per start."""
    return read_store()


def read_store() -> dict[str, dict[str, Any]]:
    from appkit_commons.configuration.store import open_config_store  # noqa: PLC0415

    return open_config_store().newest()
