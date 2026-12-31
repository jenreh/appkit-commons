"""Settings of one part (the host or an app) and where their values come from."""

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import Field, SecretStr

from appkit_commons.configuration import parts
from appkit_commons.configuration.base import BaseConfig
from appkit_commons.configuration.configuration import ApplicationConfig, Configuration
from appkit_commons.configuration.importing import check_part
from appkit_commons.configuration.parts import (
    SettingsError,
    get_part_secret,
    load_part,
    load_settings,
)
from appkit_commons.configuration.secret_backends import (
    SecretNotFoundError,
    SecretStoreError,
)
from appkit_commons.registry import ServiceRegistry


class Notes(BaseConfig):
    max_upload_mb: int = 10
    title: str = "none"
    api_key: SecretStr | None = None


class Settings(BaseConfig):
    notes: Notes = Field(default_factory=Notes)
    tokens: list[SecretStr] = []
    smtp: Notes | None = Field(default=None, alias="mail")


@pytest.fixture(autouse=True)
def secrets(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, str]]:
    """Secrets by their full name; no other name can be read."""
    values = {
        "evernote-key": "own",
        "shared-smtp": "common",
        "appkit-key": "foreign",
        "key": "without prefix",
    }

    def read(name: str) -> str:
        if name not in values:
            raise SecretNotFoundError(f"Secret '{name}' not found")
        return values[name]

    monkeypatch.setattr(parts, "get_secret", read)
    monkeypatch.setattr("appkit_commons.configuration.base.get_secret", read)
    monkeypatch.setattr("appkit_commons.configuration.importing.get_secret", read)
    parts.stored_settings.cache_clear()
    yield values
    parts.stored_settings.cache_clear()


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """The content of the configuration store."""
    data: dict[str, Any] = {}
    monkeypatch.setenv("CONFIG_STORE", "postgres")
    monkeypatch.setattr(parts, "read_store", lambda: data)
    return data


@pytest.fixture
def yaml_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[[dict[str, Any]], None]:
    """Write `config.yaml` to the folder that the YAML source reads."""
    monkeypatch.setattr(
        "appkit_commons.configuration.yaml.YamlConfigReader.__init__.__defaults__",
        (tmp_path, Path("config.yaml"), "utf-8"),
    )
    monkeypatch.setattr(
        "appkit_commons.configuration.yaml.YamlConfigSettingsSource.__init__.__defaults__",
        (None, tmp_path, Path("config.yaml"), "utf-8"),
    )

    def write(data: dict[str, Any]) -> None:
        (tmp_path / "config.yaml").write_text(yaml.safe_dump(data))

    return write


class TestSecretNames:
    def test_own_and_shared_names(self) -> None:
        settings = load_settings(
            Settings,
            {
                "notes": {"api_key": "secret:key"},
                "tokens": ["secret:key", "secret:shared:smtp"],
                "mail": {"api_key": "secret:shared:smtp"},
            },
            part="evernote",
        )

        assert settings.notes.api_key == SecretStr("own")
        assert settings.tokens == [SecretStr("own"), SecretStr("common")]
        assert settings.smtp
        assert settings.smtp.api_key == SecretStr("common")

    def test_an_empty_name_stands_for_the_key(self, secrets: dict[str, str]) -> None:
        secrets["evernote-api_key"] = "from the field name"

        settings = load_settings(
            Settings, {"notes": {"api_key": "secret:"}}, part="evernote"
        )

        assert settings.notes.api_key == SecretStr("from the field name")

    def test_the_name_of_another_app_leads_nowhere(self) -> None:
        with pytest.raises(SecretNotFoundError, match="evernote-appkit-key"):
            get_part_secret("evernote", "appkit-key")

    @pytest.mark.parametrize("name", ["appkit:key", "shared:x:y", "shared:", ":key"])
    def test_other_prefixes_are_refused(self, name: str) -> None:
        with pytest.raises(SecretStoreError, match="own and shared"):
            get_part_secret("evernote", name)

    def test_without_a_part_nothing_changes(self) -> None:
        assert Settings(notes={"api_key": "secret:key"}).notes.api_key == SecretStr(
            "without prefix"
        )
        assert load_settings(
            Settings, {"notes": {"api_key": "secret:key"}}
        ).notes.api_key == SecretStr("without prefix")

    def test_the_part_ends_with_the_call(self) -> None:
        with pytest.raises(SecretNotFoundError):
            load_settings(
                Settings, {"notes": {"api_key": "secret:none"}}, part="evernote"
            )

        assert Notes(api_key="secret:key").api_key == SecretStr("without prefix")


@pytest.mark.usefixtures("store")
class TestStoreSource:
    def test_order_of_the_sources(
        self,
        store: dict[str, Any],
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        env_file = tmp_path / "test.env"

        def value(**arguments: Any) -> int:
            return load_part(
                Settings, "evernote", env_file=str(env_file), **arguments
            ).notes.max_upload_mb

        assert value() == 10
        store["evernote"] = {"notes": {"max_upload_mb": 20, "title": "stored"}}
        parts.stored_settings.cache_clear()
        assert value() == 20
        env_file.write_text("APPS__EVERNOTE__NOTES__MAX_UPLOAD_MB=30\n")
        assert value() == 30
        monkeypatch.setenv("APPS__EVERNOTE__NOTES__MAX_UPLOAD_MB", "40")
        assert value() == 40
        assert value(notes={"max_upload_mb": 50}) == 50
        settings = load_part(Settings, "evernote", env_file=str(env_file))
        assert settings.notes.title == "stored"

    def test_environment_of_a_field_with_an_alias(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("APPS__EVERNOTE__MAIL__TITLE", "from env")

        settings = load_part(Settings, "evernote")

        assert settings.smtp
        assert settings.smtp.title == "from env"

    def test_general_variables_do_not_reach_an_app(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("TITLE", "window title")
        monkeypatch.setenv("NOTES__TITLE", "other")

        assert load_part(Settings, "evernote").notes.title == "none"

    def test_apps_see_only_their_own_part(self, store: dict[str, Any]) -> None:
        store["appkit"] = {"notes": {"title": "foreign"}}

        assert load_part(Settings, "evernote").notes.title == "none"

    def test_read_once_per_start(
        self, store: dict[str, Any], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        reads: list[int] = []

        def read() -> dict[str, Any]:
            reads.append(1)
            return store

        monkeypatch.setattr(parts, "read_store", read)

        load_part(Settings, "evernote")
        load_part(Settings, "appkit")

        assert len(reads) == 1

    def test_yaml_is_not_read(
        self, yaml_folder: Callable[[dict[str, Any]], None]
    ) -> None:
        yaml_folder({"title": "from yaml"})

        assert Notes().title == "none"

    def test_configure_reads_the_host_part(self, store: dict[str, Any]) -> None:
        store["host"] = {
            "profile": "prod",
            "app": {"version": "1", "name": "stored", "logging": "x.yaml"},
        }

        configuration = ServiceRegistry().configure(ApplicationConfig, env_file="")

        assert configuration.app.name == "stored"
        assert isinstance(configuration, Configuration)

    def test_errors_name_the_field_but_not_the_value(
        self, store: dict[str, Any]
    ) -> None:
        store["evernote"] = {"notes": {"max_upload_mb": "secret:key"}}

        with pytest.raises(SettingsError) as error:
            load_part(Settings, "evernote")

        assert "notes.max_upload_mb" in str(error.value)
        assert "evernote" in str(error.value)
        assert "own" not in str(error.value)


class TestYamlSource:
    def test_yaml_stays_the_default(
        self, yaml_folder: Callable[[dict[str, Any]], None]
    ) -> None:
        yaml_folder({"title": "from yaml"})

        assert Notes().title == "from yaml"

    def test_apps_have_a_section(
        self, yaml_folder: Callable[[dict[str, Any]], None]
    ) -> None:
        yaml_folder({"apps": {"evernote": {"notes": {"title": "from yaml"}}}})

        assert load_part(Settings, "evernote").notes.title == "from yaml"
        assert load_part(Settings, "appkit").notes.title == "none"

    def test_unknown_store(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("CONFIG_STORE", "etcd")

        with pytest.raises(ValueError, match="yaml, postgres"):
            Notes()


class TestCheckPart:
    """What may be written to the store."""

    @pytest.mark.parametrize(
        ("data", "place"),
        [
            ({"notes": {"api_key": "typed in"}}, "notes.api_key"),
            ({"mail": {"api_key": "typed in"}}, "smtp.api_key"),
            ({"tokens": ["secret:key", "typed in"]}, "tokens.1"),
        ],
    )
    def test_plain_text_is_refused_although_the_environment_wins(
        self, monkeypatch: pytest.MonkeyPatch, data: dict[str, Any], place: str
    ) -> None:
        monkeypatch.setenv("APPS__EVERNOTE__NOTES__API_KEY", "from env")
        monkeypatch.setenv("APPS__EVERNOTE__MAIL__API_KEY", "from env")
        monkeypatch.setenv("APPS__EVERNOTE__TOKENS", "[]")

        with pytest.raises(SettingsError, match=f"plain text: {place}") as error:
            check_part(Settings, "evernote", data)

        assert "typed in" not in str(error.value)

    def test_plain_text_is_refused_although_a_secret_has_the_same_value(self) -> None:
        data = {"notes": {"api_key": "own"}, "tokens": ["secret:key"]}

        with pytest.raises(SettingsError, match=r"plain text: notes\.api_key\."):
            check_part(Settings, "evernote", data)

    def test_a_reference_may_have_the_value_of_an_ordinary_setting(self) -> None:
        data = {"notes": {"title": "own", "api_key": "secret:key"}}

        settings, missing = check_part(Settings, "evernote", data)

        assert settings.notes.api_key == SecretStr("own")
        assert missing == []

    def test_invalid_value_is_refused_although_the_environment_wins(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("APPS__EVERNOTE__NOTES__MAX_UPLOAD_MB", "40")

        with pytest.raises(SettingsError, match=r"notes\.max_upload_mb"):
            check_part(Settings, "evernote", {"notes": {"max_upload_mb": "many"}})

    def test_the_environment_fills_the_gaps(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("APPS__EVERNOTE__NOTES__MAX_UPLOAD_MB", "40")

        settings, _ = check_part(Settings, "evernote", {"notes": {"title": "stored"}})

        assert (settings.notes.title, settings.notes.max_upload_mb) == ("stored", 40)
