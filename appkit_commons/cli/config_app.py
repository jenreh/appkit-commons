"""`appkit-config`: the settings of the host and its apps in PostgreSQL."""

import difflib
import getpass
from collections.abc import Iterator
from contextlib import contextmanager
from importlib.metadata import entry_points
from pathlib import Path
from typing import Annotated, Any

import typer
import yaml
from pydantic_settings import BaseSettings

from appkit_commons.cli.secret_check import parse_profiles
from appkit_commons.configuration.importing import (
    check_part,
    read_files,
    select_part,
    set_value,
)
from appkit_commons.configuration.parts import HOST_PART, SettingsError
from appkit_commons.configuration.secret_backends import SecretStoreError
from appkit_commons.configuration.store import (
    ConfigStore,
    StoredVersion,
    open_config_store,
)
from appkit_commons.configuration.yaml import DEFAULT_CONFIG_YAML

APPS_GROUP = "appkit.apps"
"""Entry points of the apps. Each one loads an object with a `config_model`."""

HOST_GROUP = "appkit.config"
"""Entry point `host`, which loads the settings class of the host."""

app = typer.Typer(
    name="appkit-config",
    help=(
        "Import, show and change the settings in the database CONFIG_DATABASE_URL. "
        "Changes apply after a restart. Secrets stay in the vault."
    ),
    no_args_is_help=True,
)


def _author() -> str:
    try:
        return getpass.getuser()
    except KeyError, OSError:
        return "unknown"


Part = Annotated[str, typer.Option("--app", help="Slug of an app, or host.")]
Author = Annotated[
    str, typer.Option(default_factory=_author, help="Name for the history.")
]
Folder = Annotated[Path, typer.Argument(help="Folder with config.yaml.")]


@contextmanager
def _errors() -> Iterator[None]:
    try:
        yield
    except (SettingsError, SecretStoreError, ValueError, OSError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1) from None


def _config_model(part: str) -> type[BaseSettings]:
    group = HOST_GROUP if part == HOST_PART else APPS_GROUP
    found = {entry.name: entry for entry in entry_points(group=group)}
    if part not in found:
        installed = ", ".join(sorted(found)) or "none"
        raise SettingsError(f"'{part}' is not installed. Installed: {installed}.")
    loaded: Any = found[part].load()
    model = loaded if part == HOST_PART else loaded.config_model
    if model is None:
        raise SettingsError(f"'{part}' has no settings.")
    return model


def _versions(store: ConfigStore, part: str) -> list[StoredVersion]:
    versions = store.history(part)
    if not versions:
        raise SettingsError(f"There are no settings of '{part}' yet.")
    return versions


def _version(versions: list[StoredVersion], number: int) -> StoredVersion:
    for entry in versions:
        if entry.version == number:
            return entry
    raise SettingsError(f"There is no version {number}.")


def _yaml(data: dict[str, Any]) -> str:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)


def _save(
    store: ConfigStore,
    part: str,
    data: dict[str, Any],
    newest: StoredVersion | None,
    author: str,
) -> None:
    if newest and newest.data == data:
        typer.echo("Nothing changed.")
        return
    based_on = newest.version if newest else 0
    version = store.save(part, data, author=author, based_on=based_on)
    typer.echo(f"Saved version {version} of {part}. It applies after a restart.")


def _report_missing(names: list[str]) -> None:
    if names:
        typer.echo("Missing secrets, add them to the vault:")
        for name in names:
            typer.echo(f"  {name}")


@app.command("import")
def import_(
    part: Part,
    folder: Folder,
    author: Author,
    profile: Annotated[
        str, typer.Option(help="Profiles to merge, comma separated.")
    ] = "",
    dry_run: Annotated[bool, typer.Option(help="Only check, save nothing.")] = False,
) -> None:
    """Import config.yaml, merged with its profiles."""
    with _errors():
        model = _config_model(part)
        selected = select_part(read_files(folder, parse_profiles(profile)), part, model)
        _, missing = check_part(model, part, selected.data)
        if selected.skipped:
            typer.echo("Skipped, not part of these settings:")
            for name in selected.skipped:
                typer.echo(f"  {name}")
        _report_missing(missing)
        if dry_run:
            typer.echo("The settings are valid. Nothing was saved.")
            return
        store = open_config_store()
        store.prepare()
        newest = next(iter(store.history(part)), None)
        _save(store, part, selected.data, newest, author)


@app.command()
def show(part: Part) -> None:
    """Print the current settings."""
    with _errors():
        typer.echo(_yaml(_versions(open_config_store(), part)[0].data), nl=False)


@app.command()
def export(part: Part, folder: Folder) -> None:
    """Write the current settings to a new config.yaml that can be imported."""
    with _errors():
        data = _versions(open_config_store(), part)[0].data
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / DEFAULT_CONFIG_YAML).open("x", encoding="utf-8") as file:
            file.write(_yaml(data if part == HOST_PART else {"app": data}))
        typer.echo(f"Wrote {folder / DEFAULT_CONFIG_YAML}.")


@app.command("set")
def set_(
    part: Part,
    name: Annotated[str, typer.Argument(help="For example notes.max_upload_mb.")],
    value: Annotated[str, typer.Argument(help="The value as YAML.")],
    author: Author,
) -> None:
    """Change one value."""
    with _errors():
        store = open_config_store()
        newest = _versions(store, part)[0]
        try:
            parsed = yaml.safe_load(value)
        except yaml.YAMLError:
            raise SettingsError(f"The value of {name} is no valid YAML.") from None
        data = set_value(_config_model(part), part, newest.data, name, parsed)
        _save(store, part, data, newest, author)


@app.command()
def diff(
    part: Part,
    old: Annotated[int | None, typer.Argument(help="Default: the one before.")] = None,
    new: Annotated[int | None, typer.Argument(help="Default: the newest.")] = None,
) -> None:
    """Compare two versions."""
    with _errors():
        versions = _versions(open_config_store(), part)
        after = _version(versions, new or versions[0].version)
        number = old if old is not None else after.version - 1
        before = _version(versions, number).data if number else {}
        lines = difflib.unified_diff(
            _yaml(before).splitlines(),
            _yaml(after.data).splitlines(),
            f"version {number}",
            f"version {after.version}",
            lineterm="",
        )
        typer.echo("\n".join(lines) or "The versions are the same.")


@app.command()
def history(part: Part) -> None:
    """List all versions."""
    with _errors():
        for entry in _versions(open_config_store(), part):
            saved_at = entry.saved_at.astimezone().strftime("%Y-%m-%d %H:%M")
            typer.echo(f"{entry.version:>4}  {saved_at}  {entry.author}")


@app.command()
def rollback(
    part: Part,
    version: Annotated[int, typer.Argument(help="The version to go back to.")],
    author: Author,
) -> None:
    """Save an old version again as the newest one."""
    with _errors():
        store = open_config_store()
        versions = _versions(store, part)
        data = _version(versions, version).data
        _, missing = check_part(_config_model(part), part, data)
        _report_missing(missing)
        _save(store, part, data, versions[0], author)
