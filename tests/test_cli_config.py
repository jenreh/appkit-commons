"""`appkit-config`: import and change the settings of the host and its apps."""

from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml
from click.testing import Result
from pydantic import Field, SecretStr
from typer.testing import CliRunner

from appkit_commons.cli import config_app
from appkit_commons.configuration import parts
from appkit_commons.configuration.base import BaseConfig
from appkit_commons.configuration.configuration import ApplicationConfig, Configuration
from appkit_commons.configuration.store import ConfigStore

PLAIN = "plain-text-value"
Run = Callable[..., Result]


class Notes(BaseConfig):
    max_upload_mb: int = 10
    folders: list[str] = []
    api_key: SecretStr | None = None
    keys: dict[str, SecretStr] = {}
    url: str = ""


class EvernoteSettings(BaseConfig):
    notes: Notes = Field(default_factory=Notes)
    model_names: list[str] = Field(default=[], alias="models")


class EvernoteApp(ApplicationConfig, EvernoteSettings):
    """What the app uses when it runs alone."""


FILES: dict[str, Any] = {
    "profile": "base",
    "server": {"host": "localhost", "port": 80, "docker_port": 80},
    "reflex": {"deploy_url": "https://example.org", "backend_port": 3031},
    "app": {
        "version": "1",
        "name": "evernote",
        "logging": "logging.yaml",
        "database": {
            "host": "db",
            "password": "secret:db",
            "pool_size": 7,
            "encryption_key": "secret:enc",
        },
        "authentication": {"session_timeout": 5},
        "notes": {"folders": ["a", "b"], "api_key": "secret:key"},
        "models": ["one", "two"],
    },
}
PROD = {"profile": "prod", "app": {"notes": {"folders": ["c"], "max_upload_mb": 20}}}


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    path = tmp_path / "configuration"
    path.mkdir()
    (path / "config.yaml").write_text(yaml.safe_dump(FILES))
    (path / "config.prod.yaml").write_text(yaml.safe_dump(PROD))
    (path / "config.big.yaml").write_text(
        yaml.safe_dump({"app": {"notes": {"max_upload_mb": 99}}})
    )
    return path


@pytest.fixture
def run(monkeypatch: pytest.MonkeyPatch, postgres_url: str) -> Run:
    monkeypatch.setenv("CONFIG_DATABASE_URL", postgres_url)
    monkeypatch.setenv("CONFIG_STORE", "postgres")
    monkeypatch.setenv("SECRET_PROVIDER", "local")
    monkeypatch.setenv("EVERNOTE_KEY", "value-of-the-secret")
    found = {
        "appkit.apps": {"evernote": SimpleNamespace(config_model=EvernoteSettings)},
        "appkit.config": {"host": Configuration[ApplicationConfig]},
    }

    def entry_points(*, group: str) -> list[SimpleNamespace]:
        return [
            SimpleNamespace(name=name, load=lambda value=value: value)
            for name, value in found[group].items()
        ]

    monkeypatch.setattr(config_app, "entry_points", entry_points)

    def call(*arguments: str | Path, code: int = 0) -> Result:
        parts.stored_settings.cache_clear()
        result = CliRunner().invoke(config_app.app, [str(item) for item in arguments])
        assert result.exit_code == code, result.output
        assert "value-of-the-secret" not in result.output
        assert PLAIN not in result.output
        return result

    return call


def write(folder: Path, notes: dict[str, Any]) -> None:
    text = yaml.safe_dump({"app": {"notes": notes}})
    (folder / "config.yaml").write_text(text)


@pytest.fixture
def stored(postgres_url: str) -> Callable[[], dict[str, Any]]:
    return ConfigStore(postgres_url).newest


class TestImport:
    def test_app(
        self, run: Run, folder: Path, stored: Callable[[], dict[str, Any]]
    ) -> None:
        result = run("import", "--app", "evernote", "--profile", "prod", folder)

        assert stored() == {
            "evernote": {
                "notes": {
                    "folders": ["c"],
                    "api_key": "secret:key",
                    "max_upload_mb": 20,
                },
                "models": ["one", "two"],
            }
        }
        for name in ("server", "reflex", "app.database", "app.authentication"):
            assert name in result.output
        assert "version 1" in result.output

    def test_second_import_changes_nothing(
        self, run: Run, folder: Path, postgres_url: str
    ) -> None:
        run("import", "--app", "evernote", folder)

        result = run("import", "--app", "evernote", folder)

        assert "Nothing changed" in result.output
        assert len(ConfigStore(postgres_url).history("evernote")) == 1

    def test_dry_run_writes_nothing(self, run: Run, folder: Path) -> None:
        result = run("import", "--app", "evernote", "--dry-run", folder)

        assert "Nothing was saved" in result.output
        assert "max_upload_mb" not in result.output
        run("show", "--app", "evernote", code=1)

    def test_host_without_bootstrap_values(
        self, run: Run, folder: Path, stored: Callable[[], dict[str, Any]]
    ) -> None:
        result = run("import", "--app", "host", folder)

        host = stored()["host"]
        assert host["server"]["port"] == 80
        assert host["reflex"] == {"backend_port": 3031}
        assert host["app"]["database"] == {
            "pool_size": 7,
            "encryption_key": "secret:enc",
        }
        for name in ("app.database.host", "app.database.password", "reflex.deploy_url"):
            assert name in result.output

    def test_missing_secrets_are_listed(self, run: Run, folder: Path) -> None:
        write(folder, {"api_key": "secret:shared:smtp", "url": "secret:address"})

        result = run("import", "--app", "evernote", folder)

        assert "evernote-address" in result.output
        assert "shared-smtp" in result.output
        assert "version 1" in result.output

    def test_a_number_cannot_be_checked_without_its_secret(
        self, run: Run, folder: Path
    ) -> None:
        write(folder, {"max_upload_mb": "secret:mb"})

        result = run("import", "--app", "evernote", folder, code=1)

        assert "evernote-mb" in result.output

    @pytest.mark.parametrize(
        ("notes", "place"),
        [
            ({"api_key": PLAIN}, "notes.api_key"),
            ({"keys": {"one": PLAIN}}, "notes.keys.one"),
            ({"url": f"https://me:{PLAIN}@example.org"}, "notes.url"),
        ],
    )
    def test_plain_text_secrets_are_refused(
        self, run: Run, folder: Path, notes: dict[str, Any], place: str
    ) -> None:
        write(folder, notes)

        result = run("import", "--app", "evernote", folder, code=1)

        assert place in result.output
        assert "secret:" in result.output

    def test_invalid_value(self, run: Run, folder: Path) -> None:
        write(folder, {"max_upload_mb": PLAIN})

        result = run("import", "--app", "evernote", folder, code=1)

        assert "notes.max_upload_mb" in result.output

    def test_unknown_app(self, run: Run, folder: Path) -> None:
        result = run("import", "--app", "other", folder, code=1)

        assert "evernote" in result.output

    @pytest.mark.parametrize("arguments", [["--profile", "typo"], []])
    def test_missing_file(
        self, run: Run, folder: Path, arguments: list[str], tmp_path: Path
    ) -> None:
        source = folder if arguments else tmp_path / "nowhere"

        result = run("import", "--app", "evernote", *arguments, source, code=1)

        assert "config." in result.output

    @pytest.mark.parametrize("profiles", [[], ["prod"], ["prod", "big"]])
    def test_same_settings_as_the_files(
        self,
        run: Run,
        folder: Path,
        profiles: list[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """SC6: the store gives the app the settings that the files gave it."""
        monkeypatch.setenv("KEY", "value-of-the-secret")
        monkeypatch.setenv("DB", "x")
        monkeypatch.setenv("ENC", "x")
        reader = parts.YamlConfigReader(yaml_file_path=folder)
        alone = EvernoteApp(**reader.read_and_merge_files(profiles)["app"])

        run("import", "--app", "evernote", "--profile", ",".join(profiles), folder)
        in_host = parts.load_part(EvernoteSettings, "evernote", env_file=None)

        assert in_host.notes == alone.notes
        assert in_host.model_names == alone.model_names


class TestChange:
    @pytest.fixture(autouse=True)
    def imported(self, run: Run, folder: Path) -> None:
        run("import", "--app", "evernote", "--author", "importer", folder)

    def test_show(self, run: Run) -> None:
        shown = yaml.safe_load(run("show", "--app", "evernote").stdout)

        assert shown["notes"] == {"folders": ["a", "b"], "api_key": "secret:key"}

    def test_set(self, run: Run, stored: Callable[[], dict[str, Any]]) -> None:
        run("set", "--app", "evernote", "notes.max_upload_mb", "50")
        run("set", "--app", "evernote", "notes.folders", "[x, y]")

        assert stored()["evernote"]["notes"] == {
            "folders": ["x", "y"],
            "api_key": "secret:key",
            "max_upload_mb": 50,
        }

    @pytest.mark.parametrize(
        ("name", "value"),
        [
            ("notes.max_upload_mb", PLAIN),
            ("notes.api_key", PLAIN),
            ("notes.max_uplod_mb", "5"),
            ("other", "5"),
            ("notes.max_upload_mb.deeper", "5"),
        ],
    )
    def test_set_refuses(self, run: Run, name: str, value: str) -> None:
        result = run("set", "--app", "evernote", name, value, code=1)

        assert name.removesuffix(".deeper") in result.output

    def test_bootstrap_value_stays_outside(self, run: Run, folder: Path) -> None:
        run("import", "--app", "host", folder)

        result = run("set", "--app", "host", "app.database.host", "other", code=1)

        assert "environment" in result.output

    def test_history_diff_and_rollback(
        self, run: Run, stored: Callable[[], dict[str, Any]]
    ) -> None:
        before = stored()
        run("set", "--app", "evernote", "--author", "changer", "notes.url", "http://x")

        history = run("history", "--app", "evernote").output
        difference = run("diff", "--app", "evernote").output
        run("rollback", "--app", "evernote", "1")

        assert "importer" in history
        assert "changer" in history
        assert "+  url: http://x" in difference
        assert stored() == before
        assert "3" in run("history", "--app", "evernote").output
        assert "url" not in run("diff", "--app", "evernote", "1", "3").output
        run("rollback", "--app", "evernote", "9", code=1)

    def test_export_can_be_imported(
        self, run: Run, tmp_path: Path, folder: Path
    ) -> None:
        run("import", "--app", "host", folder)
        for part in ("evernote", "host"):
            target = tmp_path / part
            run("export", "--app", part, target)
            assert "Nothing changed" in run("import", "--app", part, target).output
            run("export", "--app", part, target, code=1)


def test_missing_store(run: Run, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CONFIG_DATABASE_URL")

    assert "CONFIG_DATABASE_URL" in run("show", "--app", "host", code=1).output
