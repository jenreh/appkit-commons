# Configuration

Settings are typed Python classes. Their values come from YAML files and
environment variables. They build on
[Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/).

## Add your own settings

Derive a section from `BaseConfig`, and add it to a class derived from
`ApplicationConfig`.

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


configuration = service_registry().configure(AppConfig)
print(configuration.app.mail.host)
```

Then set the values in `configuration/config.yaml`:

```yaml
profile: local
app:
  version: "0.1.0"
  name: demo
  logging: logging.yaml
  mail:
    host: smtp.example.com
    password: secret:mail-password
```

A value that starts with `secret:` is read from your [secret store](secrets.md).

## Where values come from

If more than one source sets a value, the source higher in this list wins.

![Arguments win over the environment and .env, then come the active profiles and config.yaml. BaseConfig replaces secret references, and the service registry keeps the result](../diagrams/configuration-sources.svg)

1. Arguments you pass to the class
2. Environment variables and the `.env` file. Use `__` between levels, e.g.
   `APP__MAIL__HOST`. A value in `.env` replaces the same variable in your shell.
3. `configuration/config.<profile>.yaml` for each active profile
4. `configuration/config.yaml`

The `configuration` folder is looked up in the folder you start the application
from.

> [!NOTE]
> Importing `appkit_commons` looks for `.env` in the folder of the installed
> package and then in each folder above it. It finds the file of your project if
> the virtual environment is inside the project folder. Otherwise `configure`
> still reads `.env` from the current folder, but then your shell wins, and
> `secret:` values are not looked up in the file.

> [!WARNING]
> A field that you leave out of the YAML files is also read from an environment
> variable with its plain name. `MailConfig.host` then takes the value of `HOST`.
> To prevent this, give the section its own prefix with
> `model_config = SettingsConfigDict(env_prefix="app_mail_")` from
> `pydantic_settings`.

## Use profiles

A profile is an extra YAML file that changes some values, e.g.
`configuration/config.debug.yaml`. `PROFILES` names the active profiles,
separated by commas. A later profile wins over an earlier one.
If a profile has no file, you only get a warning in the log.

```sh
PROFILES=local,debug uv run python main.py
```

## What the configuration holds

`configure` returns a `Configuration` with these fields.

| Field | Holds |
| --- | --- |
| `profile` | The name of the profile. Required |
| `app` | Your settings class. `version`, `name` and `logging` are required |
| `server` | Optional. `host`, `port` and `docker_port` are required if you use it |
| `reflex` | Optional settings of a Reflex app |

## Read settings anywhere

`configure` also puts each settings section into the service registry, which
holds one object per class. Ask for the section you need:

```python
mail = service_registry().get(MailConfig)
```

Call `get` inside your functions, not when a module is imported. It raises
`KeyError` if nothing is registered for the class. If two sections use the same
class, you get the first one.

You can keep your own services in the registry too, with `register`,
`register_as`, `has` and `unregister`.
