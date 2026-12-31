# Get started

appkit-commons gives a Python application its settings, secrets, database
access and scheduled jobs. You need Python 3.14 or newer. This page takes you
from installation to a first running application.

## 1. Install

```sh
uv add appkit-commons
```

Some features need more packages. Add them as extras, e.g.
`uv add "appkit-commons[azure,cli]"`.

| Extra | You need it for |
| --- | --- |
| `pgqueuer` | Scheduled jobs with PGQueuer, the default [scheduler](scheduler.md) |
| `apscheduler` | Scheduled jobs with APScheduler, for seconds and exact calendar intervals |
| `azure` | Secrets from Azure Key Vault or appkit-vault |
| `aws` | Secrets from AWS SSM Parameter Store |
| `windows` | Secrets from the Windows Credential Manager |
| `vault` | Secrets from an appkit-vault in PostgreSQL |
| `cli` | The `appkit-secrets` and `appkit-config` commands |

For PostgreSQL, also install a driver, e.g. `uv add "psycopg[binary]"`.

## 2. Add a configuration file

Create `configuration/config.yaml` in your project folder. This example uses
SQLite, so you don't need a database server.

```yaml
profile: local
app:
  version: "0.1.0"
  name: demo
  logging: logging.yaml
  database:
    type: sqlite
    name: demo.db
```

## 3. Load it in your application

Create `main.py`:

```python
from appkit_commons.configuration.configuration import ApplicationConfig
from appkit_commons.configuration.logging import init_logging
from appkit_commons.database.session import get_session_manager
from appkit_commons.registry import service_registry
from sqlalchemy import text

configuration = service_registry().configure(ApplicationConfig)
init_logging(configuration)

with get_session_manager().session() as session:
    print(session.execute(text("select 1")).scalar())
```

Run it from the project folder. It prints `1`.

```sh
uv run python main.py
```

`init_logging` reads `configuration/logging.yaml`, which uses the format of
Python's `logging.config.dictConfig`. You can leave the file out.

> [!NOTE]
> Importing `appkit_commons` loads your `.env` file, and its values replace
> variables of the same name in your shell. The virtual environment has to be
> inside your project folder for this. See
> [Where values come from](configuration.md#where-values-come-from). Set
> `PYTHON_DOTENV_DISABLED=1` to turn this off.

## Next steps

- [Add your own settings and profiles](configuration.md)
- [Decouple your code with the service registry](registry.md)
- [Keep passwords out of the configuration](secrets.md)
- [Store data](database.md)
- [Run a job every night](scheduler.md)
