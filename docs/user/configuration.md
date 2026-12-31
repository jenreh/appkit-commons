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
3. `configuration/config.<profile>.yaml` for each active [profile](#profiles-and-inheritance)
4. `configuration/config.yaml`

If several apps share one server, their settings can come from
[PostgreSQL](config-store.md) instead of YAML files.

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

## Profiles and inheritance

An application runs in several places, e.g. on your laptop and in production.
Most settings are the same everywhere and only a few differ. You write the
common settings once in `config.yaml`. For each difference you add a profile,
which is a file named `config.<profile>.yaml` in the same folder.

A profile inherits every value from `config.yaml`. It only contains the values
that it changes.

`PROFILES` names the active profiles, separated by commas.

```sh
PROFILES=prod uv run python main.py
```

You can also set `PROFILES` in your `.env` file, under the conditions described
in [Where values come from](#where-values-come-from). Without `PROFILES`, only
`config.yaml` is used.

### Combine profiles

You can activate more than one profile. appkit-commons starts with
`config.yaml` and then applies each profile in the order you name them. A later
profile wins over an earlier one.

This way each profile can cover one concern. In the following example, `prod`
describes the production servers and `debug` turns on extra output. You can add
`debug` to any other profile without copying its values.

![config.yaml is applied first, then config.prod.yaml and then config.debug.yaml. The result takes each value from the last file that sets it](../diagrams/profile-merge.svg)

`configuration/config.yaml` holds the common settings:

```yaml
profile: local
app:
  version: "1.0.0"
  name: shop
  logging: logging.yaml
  database:
    host: localhost
    name: shop
    password: secret:db-password
```

`configuration/config.prod.yaml` changes where the database is:

```yaml
profile: prod
app:
  database:
    host: db.example.com
    ssl_mode: require
```

`configuration/config.debug.yaml` logs more:

```yaml
app:
  logging: logging.debug.yaml
  database:
    echo: true
```

With `PROFILES=prod,debug` the application sees these values:

| Setting | Value | Set by |
| --- | --- | --- |
| `profile` | `prod` | `config.prod.yaml` |
| `app.name` | `shop` | `config.yaml` |
| `app.logging` | `logging.debug.yaml` | `config.debug.yaml` |
| `app.database.host` | `db.example.com` | `config.prod.yaml` |
| `app.database.name` | `shop` | `config.yaml` |
| `app.database.ssl_mode` | `require` | `config.prod.yaml` |
| `app.database.echo` | `true` | `config.debug.yaml` |

### How values are merged

| In a profile you write | Result |
| --- | --- |
| A section, e.g. `database:` with some keys | The keys are merged into the section, level by level |
| A single value | It replaces the earlier value |
| A list | It replaces the whole list. Items are not added |
| A new key | It is added |
| A key with no value | It is set to empty, which removes a whole section |

> [!WARNING]
> Do not leave a section name in a profile without any keys under it. The
> section from `config.yaml` is then lost, and `configure` can fail.

Environment variables are applied after all profiles. They also replace single
values, so `APP__DATABASE__HOST` changes the host and keeps the rest of the
section.

### The `profile` setting

`profile` and `PROFILES` are two different things. `PROFILES` chooses which
files are read. `profile` is a normal setting that your code can read, e.g. to
show where the application runs. It does not choose any file. Set it in each
profile file that describes a place, as `config.prod.yaml` does above.

A profile without a file is skipped, and you get a warning in the log. Check the
spelling in `PROFILES` if a value is not what you expect.

## What the configuration holds

`configure` returns a `Configuration` with these fields.

| Field | Holds |
| --- | --- |
| `profile` | The name of the profile. Required |
| `app` | Your settings class. `version`, `name` and `logging` are required |
| `server` | Optional. `host`, `port` and `docker_port` are required if you use it |
| `reflex` | Optional settings of a Reflex app |

## Read settings anywhere

`configure` also puts each settings section into the
[service registry](registry.md). Ask for the section you need:

```python
mail = service_registry().get(MailConfig)
```

This way your code depends on `MailConfig` only, and not on your application
class or on the YAML files. [Service registry](registry.md) explains why this is
useful.
