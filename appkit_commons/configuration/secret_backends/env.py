import os
import re

from appkit_commons.configuration.secret_backends.base import SecretNotFoundError


def env_var_name(name: str) -> str:
    """The shell variable for a secret: `mn-db.user` -> `MN_DB_USER`."""
    return re.sub(r"[-.]", "_", name).upper()


def env_candidates(name: str) -> tuple[str, ...]:
    """The environment variable names a secret is looked up under, in order."""
    dashes_replaced = name.replace("-", "_").upper()
    variable = env_var_name(name)
    candidates = (
        name,
        name.upper(),
        dashes_replaced,
        dashes_replaced.lower(),
        variable,
        variable.lower(),
    )
    return tuple(dict.fromkeys(candidates))


class EnvSecretBackend:
    """
    Read secrets from environment variables.

    Supported naming conventions:
    - Direct key lookup: key -> env[key]
    - Uppercase transformation: key -> env[key.upper()]
    - Dash-to-underscore: avui-db-user -> AVUI_DB_USER (and lowercase variant)
    - Shell variable: avui-db.user -> AVUI_DB_USER (and lowercase variant)
    """

    def get(self, name: str) -> str:
        candidates = env_candidates(name)
        for candidate in candidates:
            value = os.getenv(candidate)
            if value is not None:
                return value

        raise SecretNotFoundError(
            f"Secret '{name}' not found in environment variables. "
            f"Tried: {', '.join(candidates)}"
        )
