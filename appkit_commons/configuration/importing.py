"""Take the settings of one part out of YAML files and check them."""

import json
import re
from collections.abc import Iterator
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, SecretBytes, SecretStr
from pydantic_settings import BaseSettings

from appkit_commons.configuration.base import is_secret_reference
from appkit_commons.configuration.parts import (
    HOST_PART,
    SettingsError,
    known_keys,
    load_settings,
    part_entry_name,
    part_env_prefix,
)
from appkit_commons.configuration.secret_backends import SecretNotFoundError
from appkit_commons.configuration.secret_provider import get_secret
from appkit_commons.configuration.yaml import DEFAULT_CONFIG_YAML, YamlConfigReader

BOOTSTRAP_VALUES = (
    "app.database.type",
    "app.database.url",
    "app.database.url_override",
    "app.database.host",
    "app.database.listen_host",
    "app.database.port",
    "app.database.name",
    "app.database.username",
    "app.database.password",
    "app.database.ssl_mode",
    "reflex.frontend_path",
    "reflex.deploy_url",
    "reflex.api_url",
)
"""Host values that are needed before the store can be read, or by the build."""

_HOST_OWNED = {"database", "authentication"}
_URL_WITH_PASSWORD = re.compile(r"://[^/\s:@]*:[^/\s@]+@")


@dataclass(frozen=True)
class PartSettings:
    data: dict[str, Any]
    skipped: list[str]


def read_files(folder: Path, profiles: list[str]) -> dict[str, Any]:
    """`config.yaml` merged with its profiles."""
    stem, suffix = DEFAULT_CONFIG_YAML.stem, DEFAULT_CONFIG_YAML.suffix
    names = [str(DEFAULT_CONFIG_YAML), *(f"{stem}.{p}{suffix}" for p in profiles)]
    for name in names:
        if not (folder / name).is_file():
            raise SettingsError(f"There is no {folder / name}.")
    merged = YamlConfigReader(yaml_file_path=folder).read_and_merge_files(profiles)
    # JSON has no dates; the settings classes read them from text again.
    return json.loads(json.dumps(merged, default=str))


def select_part(
    files: dict[str, Any], part: str, model: type[BaseSettings]
) -> PartSettings:
    """The settings that `part` may keep in the store."""
    if part == HOST_PART:
        skipped = [name for name in BOOTSTRAP_VALUES if _remove(files, name)]
        return PartSettings(files, skipped)
    section = files.get("app") or {}
    known = known_keys(model) - _HOST_OWNED
    skipped = [key for key in files if key != "app"]
    skipped += [f"app.{key}" for key in section if key not in known]
    data = {key: value for key, value in section.items() if key in known}
    return PartSettings(data, skipped)


def _remove(data: dict[str, Any], name: str) -> bool:
    *parents, last = name.split(".")
    node: Any = data
    for key in parents:
        node = node.get(key) if isinstance(node, dict) else None
    if not isinstance(node, dict) or last not in node:
        return False
    del node[last]
    return True


def check_part[T: BaseSettings](
    model: type[T], part: str, data: dict[str, Any]
) -> tuple[T, list[str]]:
    """Build the settings from `data`, before it is written to the store.

    The environment only fills gaps here. On the server it wins, but then it would
    hide an invalid value or a secret in plain text that is about to be stored.

    Returns:
        The settings and the full names of the secrets that nobody stored yet.

    Raises:
        SettingsError: For invalid values and for secrets in plain text.
    """
    missing: set[str] = set()
    secrets: set[str] = set()

    def read(name: str) -> str:
        full_name = part_entry_name(part, name)
        try:
            value = get_secret(full_name)
        except SecretNotFoundError:
            missing.add(full_name)
            value = ""
        secrets.add(value)
        return value

    texts = dict(_texts(data))
    _refuse(
        part,
        (place for place, text in texts.items() if _URL_WITH_PASSWORD.search(text)),
    )
    try:
        settings = load_settings(
            model,
            data,
            part=part,
            env_prefix=part_env_prefix(part),
            read_secret=read,
            data_wins=True,
        )
    except SettingsError as exc:
        if missing:
            raise SettingsError(
                f"{exc}. These secrets are missing, which can be the reason: "
                f"{', '.join(sorted(missing))}"
            ) from None
        raise
    unexplained = set(texts.values()) - secrets
    _refuse(part, _plain_secrets(settings, data, unexplained))
    return settings, sorted(missing)


def _refuse(part: str, places: Iterator[str]) -> None:
    if found := ", ".join(places):
        raise SettingsError(
            f"Secret in plain text: {found}. Store it in the vault as "
            f"{part}-<name> and write secret:<name> here."
        )


def _texts(node: Any, place: str = "") -> Iterator[tuple[str, str]]:
    """Every value below `node` as text, with its place."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _texts(value, _join(place, key))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _texts(value, _join(place, index))
    elif node not in (None, ""):
        yield place, str(node)


def _plain_secrets(
    node: Any, source: Any, texts: AbstractSet[str], place: str = ""
) -> Iterator[str]:
    """The places of all secret fields below `node` that `source` gives in plain text.

    `source` is the input of `node`. Where a validator moved the value, the input
    is unknown, and a secret counts as plain text if it is one of `texts`.
    """
    if isinstance(node, (SecretStr, SecretBytes)):
        value = node.get_secret_value()
        text = value.decode(errors="replace") if isinstance(value, bytes) else value
        if _is_plain(text, source, texts):
            yield place
        return
    for key, value, value_source in _children(node, source):
        yield from _plain_secrets(value, value_source, texts, _join(place, key))


def _is_plain(text: str, source: Any, texts: AbstractSet[str]) -> bool:
    if not isinstance(source, str):
        return text in texts
    # A reference that nobody resolved is still there as the value.
    return bool(source) and (not is_secret_reference(source) or text == source)


def _children(node: Any, source: Any) -> Iterator[tuple[object, Any, Any]]:
    """Key, value and input of everything directly below `node`."""
    if isinstance(node, BaseModel):
        for name in node.model_fields_set:
            info = type(node).model_fields.get(name)
            aliases = (info.alias, info.validation_alias) if info else ()
            keys = [key for key in (*aliases, name) if isinstance(key, str)]
            yield name, getattr(node, name), _first(source, keys)
    elif isinstance(node, dict):
        for key, value in node.items():
            yield key, value, _first(source, [str(key)])
    elif isinstance(node, (list, tuple)):
        inputs = source if isinstance(source, list) else []
        for index, value in enumerate(node):
            yield index, value, inputs[index] if index < len(inputs) else None
    elif isinstance(node, (set, frozenset)):
        for index, value in enumerate(node):
            yield index, value, None


def _first(source: Any, keys: list[str]) -> Any:
    if not isinstance(source, dict):
        return None
    return next((source[key] for key in keys if key in source), None)


def _join(place: str, key: object) -> str:
    return f"{place}.{key}" if place else str(key)


def set_value(
    model: type[BaseSettings], part: str, data: dict[str, Any], name: str, value: Any
) -> dict[str, Any]:
    """A copy of `data` with one more value, e.g. `notes.max_upload_mb`."""
    if part == HOST_PART and name in BOOTSTRAP_VALUES:
        raise SettingsError(
            f"{name} is needed before the store can be read. Set it in the environment."
        )
    changed = json.loads(json.dumps(data))
    *parents, last = name.split(".")
    node = changed
    for key in parents:
        node = node.setdefault(key, {})
        if not isinstance(node, dict):
            raise SettingsError(f"{name} does not exist: {key} is a single value.")
    node[last] = json.loads(json.dumps(value, default=str))
    settings, _ = check_part(model, part, changed)
    _require_field(settings, name)
    return changed


def _require_field(settings: BaseModel, name: str) -> None:
    """Refuse a name that the settings classes would silently ignore."""
    node: Any = settings
    for key in name.split("."):
        if not isinstance(node, BaseModel):
            return
        fields = type(node).model_fields
        field = next(
            (
                field
                for field, info in fields.items()
                if key in (field, info.alias, info.validation_alias)
            ),
            None,
        )
        if field is None:
            raise SettingsError(f"{name} does not exist: there is no field '{key}'.")
        node = getattr(node, field)
