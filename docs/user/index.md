# Get started

appkit-commons is a Python library. It needs Python 3.13 or newer.

## Install

```sh
uv add appkit-commons
```

Features with heavy dependencies are extras:

| Extra | Adds |
| --- | --- |
| `apscheduler` | The APScheduler backend of the scheduler |
| `pgqueuer` | The PGQueuer backend of the scheduler |
| `openai` | `appkit_commons.ai.openai_client_service` |
| `azure` | Azure Key Vault and appkit-vault secrets |
| `aws` | AWS SSM Parameter Store secrets |
| `windows` | Windows Credential Manager secrets |
| `cli` | The `appkit-secrets` command |

```sh
uv add "appkit-commons[azure,cli]"
```

PostgreSQL needs a `psycopg` driver with `libpq`, for example `psycopg[binary]`.

## A first application

Put the settings into `configuration/config.yaml` in the project folder:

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

Load them once at startup:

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

`init_logging` reads `configuration/logging.yaml` in the format of Python's
`logging.config.dictConfig`. Without the file, logging stays unchanged.

> [!NOTE]
> Importing `appkit_commons` loads `.env` from the current folder with
> `override=True`, so values in `.env` win over the shell. Set
> `PYTHON_DOTENV_DISABLED=1` to use shell variables only.
