import logging
from collections.abc import Callable
from typing import Any

from pydantic import model_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)

from appkit_commons.configuration.parts import (
    ConfigStoreKind,
    active_profiles,
    config_store,
    current_scope,
)
from appkit_commons.configuration.secret_provider import SECRET, get_secret
from appkit_commons.configuration.yaml import YamlConfigSettingsSource

logger = logging.getLogger(__name__)


def is_secret_reference(s: str) -> bool:
    return s.lower().startswith(SECRET)


def _replace_value_if_secret(
    key: str, value: Any, secret_function: Callable[[str], str]
) -> Any:
    if isinstance(value, list):
        return [_replace_value_if_secret(key, item, secret_function) for item in value]

    if not isinstance(value, str):
        return value

    value = str(value)
    if not is_secret_reference(value):
        return value

    # remove SECRET from value
    # 1. secret:mysecret -> mysecret
    secret_len = len(SECRET)
    value = value[secret_len:]
    key = value if len(value) > 0 else key
    return secret_function(key)


class BaseConfig(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore", env_nested_delimiter="__")

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        environment = (env_settings, dotenv_settings, file_secret_settings)
        if scope := current_scope():
            return scope.sources(settings_cls, init_settings, environment)
        if config_store() is not ConfigStoreKind.YAML:
            return (init_settings, *environment)

        profiles = active_profiles()
        logger.debug("Active profiles: \x1b[31;1m%s\x1b[0m", profiles)
        yaml_settings = YamlConfigSettingsSource(settings_cls, profiles=profiles)
        return (init_settings, *environment, yaml_settings)

    @model_validator(mode="before")
    @classmethod
    def secret_update(cls, values: dict[str, Any]) -> dict[str, Any]:
        scope = current_scope()
        read = scope.read_secret if scope else get_secret
        return {k: _replace_value_if_secret(k, v, read) for k, v in values.items()}
