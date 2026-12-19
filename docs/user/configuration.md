# Configuration

## Settings classes

Settings are [Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/).
Derive sections from `BaseConfig` and the application section from `ApplicationConfig`.

```python
from appkit_commons.configuration.base import BaseConfig
from appkit_commons.configuration.configuration import ApplicationConfig
from appkit_commons.registry import service_registry
from pydantic import SecretStr


class MailConfig(BaseConfig):
    host: str = "localhost"
    password: SecretStr = SecretStr("")


class AppConfig(ApplicationConfig):
    mail: MailConfig = MailConfig()


configuration = service_registry().configure(AppConfig, env_file=".env")
configuration.app.mail.host
```

`configure` returns a `Configuration` with these fields:

| Field | Type | Holds |
| --- | --- | --- |
| `profile` | `str` | Required name of the profile |
| `server` | `ServerConfig` or `None` | Host, ports, protocol and workers |
| `reflex` | `ReflexConfig` or `None` | Settings of a Reflex app |
| `app` | your class | Required `version`, `name` and `logging`, plus your sections |

## Where values come from

The first source that has a value wins:

1. Arguments passed to the class
2. Environment variables, with `__` between levels, for example `APP__MAIL__HOST`
3. The `.env` file
4. Files in Pydantic's secrets directory, if you configure one
5. `configuration/config.<profile>.yaml` for each profile in `PROFILES`
6. `configuration/config.yaml`

## Profiles

`PROFILES` is a comma separated list. The files are merged into `config.yaml`
in that order, so a later profile wins.

```sh
PROFILES=local,debug python -m myapp
```

## The service registry

`service_registry()` returns one registry per process that holds one instance
per class. `configure` registers the configuration and every nested settings
object, so code can ask for the section it needs:

```python
mail = service_registry().get(MailConfig)
```

`get` raises `KeyError` when nothing is registered for the class. Use
`register`, `register_as`, `has` and `unregister` for your own services. Call
`get` inside functions, not at import time.
