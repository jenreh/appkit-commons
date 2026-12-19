"""Names under which the `local` provider looks up a secret."""

import pytest

from appkit_commons.cli.secrets_app import env_var_name
from appkit_commons.configuration.secret_backends import SecretNotFoundError
from appkit_commons.configuration.secret_backends.env import EnvSecretBackend


class TestEnvSecretBackend:
    @pytest.mark.parametrize("name", ["db-password", "db.password", "mn-db.user"])
    def test_finds_the_name_that_the_env_command_exports(
        self, name: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(env_var_name(name), "value")

        assert EnvSecretBackend().get(name) == "value"

    @pytest.mark.parametrize(
        "variable",
        ["mn-db.user", "MN-DB.USER", "MN_DB.USER", "mn_db.user", "mn_db_user"],
    )
    def test_accepts_other_spellings(
        self, variable: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(variable, "value")

        assert EnvSecretBackend().get("mn-db.user") == "value"

    def test_error_names_each_variable_once(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        for variable in ("token", "TOKEN"):
            monkeypatch.delenv(variable, raising=False)

        with pytest.raises(SecretNotFoundError, match=r"Tried: token, TOKEN$"):
            EnvSecretBackend().get("token")
