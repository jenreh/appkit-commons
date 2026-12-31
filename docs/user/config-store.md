# Settings in PostgreSQL

If several apps run in one server, their settings can live in one PostgreSQL
database instead of YAML files. An app that runs alone does not need this and
keeps its [YAML files](configuration.md).

Each **part** of the deployment has its own settings. A part is `host`, or the
short name of an app, its slug.

## Set up the store

1. Install the packages:

   ```sh
   uv add "appkit-commons[cli,vault]"
   ```

2. Set these variables:

   | Variable | Meaning |
   | --- | --- |
   | `CONFIG_STORE` | `postgres`. The default is `yaml` |
   | `CONFIG_DATABASE_URL` | `postgresql://<user>:<password>@<host>/<database>` |

3. Import the YAML files of an app. Try it first with `--dry-run`:

   ```sh
   appkit-config import --app evernote --profile prod --dry-run configuration
   appkit-config import --app evernote --profile prod configuration
   ```

The settings are in the table `config.settings`. The server reads them once when
it starts, so a change applies after a restart. YAML files are not read then.

> [!IMPORTANT]
> The address and login of the database, the vault passphrase, `CONFIG_STORE` and
> `SECRET_PROVIDER` always stay in the environment, because the server needs them
> before it can read the store.

## What an import does

- It merges `config.yaml` with the profiles and stores the result. The store itself
  has no profiles.
- For an app it takes the `app` section, without `app.database` and
  `app.authentication`. For `host` it takes everything except the values that the
  server needs before it can read the store. It lists what it skips.
- It checks the values with the settings class of the part.
- It refuses a secret in plain text and names the field, but never the value.
- It lists the secrets that are missing in the vault.
- If nothing changed, it saves nothing.

## Change settings

| Command | Does |
| --- | --- |
| `appkit-config show --app <part>` | Prints the current settings |
| `appkit-config set --app <part> notes.max_upload_mb 50` | Changes one value, written as YAML |
| `appkit-config history --app <part>` | Lists all versions |
| `appkit-config diff --app <part> [<old> <new>]` | Compares two versions, by default the last two |
| `appkit-config rollback --app <part> <version>` | Saves an old version again as the newest one |
| `appkit-config export --app <part> <folder>` | Writes a `config.yaml` that can be imported |

No command prints a secret, because the store only holds `secret:` references. If
two people save at the same time, the second one gets an error.

## Override a value

Environment variables win over the store. For an app, the name starts with `APPS__`
and the slug:

```sh
APPS__EVERNOTE__NOTES__MAX_UPLOAD_MB=100
```

For `host` the names are the usual ones, e.g. `APP__DATABASE__POOL_SIZE`. Other
variables do not reach the settings of an app.

## Secrets of an app

The name of the part is put in front of a secret name:

| In the settings of `evernote` | Name in the vault |
| --- | --- |
| `secret:api-key` | `evernote-api-key` |
| `secret:shared:smtp` | `shared-smtp` |

> [!WARNING]
> This prevents mistakes, not attacks. All apps run in one process, so a malicious
> app can read everything. Only install apps you trust.

## In code

The host builds the settings of each part:

```python
from appkit_commons.configuration.parts import get_part_secret, load_part

settings = load_part(EvernoteSettings, "evernote")
token = get_part_secret("evernote", "api-key")
```

`service_registry().configure(...)` reads the part `host` on its own.
`load_part` also works with `CONFIG_STORE=yaml`. It then reads the section
`apps.<slug>` of `config.yaml`.

`appkit-config` finds the settings class of an app through the entry point group
`appkit.apps`, whose objects have a `config_model`. The class of the host is the
entry point `host` in the group `appkit.config`.
