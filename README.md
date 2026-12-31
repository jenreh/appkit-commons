<div align="center">

# appkit-commons

  **Configuration, secrets, database access and scheduling for AppKit apps**

  ![Version](https://img.shields.io/badge/version-2.2.1-blue)
  [![License: MIT](https://img.shields.io/badge/license-MIT-green)](https://github.com/jenreh/appkit-commons/blob/main/LICENSE.md)
  [![Python](https://img.shields.io/badge/python-3.14%2B-orange)](https://www.python.org)

  [Quick start](#quick-start) • [User guide](https://github.com/jenreh/appkit-commons/blob/main/docs/user/index.md) • [Developer guide](https://github.com/jenreh/appkit-commons/blob/main/docs/developer/index.md) • [Branching](#branching)

</div>

---

## Features

- Typed configuration from YAML profiles and environment variables
- `secret:` values from the environment, macOS Keychain, Windows Credential Manager, Azure Key Vault, [appkit-vault](https://github.com/jenreh/appkit-vault) or AWS SSM
- The `appkit-secrets` command to manage those secrets
- Settings of several apps in one PostgreSQL database, managed with `appkit-config`
- SQLAlchemy sessions, a generic repository and encrypted columns
- Scheduled jobs with PGQueuer (default) or APScheduler
- Service registry, security middleware, SSRF guard and password hashing
- A pytest plugin for applications that use the package

![YAML files, the environment and the secret store feed the configuration, and the service registry passes it to the database and the scheduler](https://raw.githubusercontent.com/jenreh/appkit-commons/main/docs/diagrams/overview.svg)

## Quick start

```sh
uv add appkit-commons
```

`configuration/config.yaml`:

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

```python
from appkit_commons.configuration.configuration import ApplicationConfig
from appkit_commons.database.session import get_session_manager
from appkit_commons.registry import service_registry
from sqlalchemy import text

configuration = service_registry().configure(ApplicationConfig)

with get_session_manager().session() as session:
    print(session.execute(text("select 1")).scalar())
```

## Agent skill

This repository is a plugin marketplace with one plugin, `appkit-commons`, which teaches
coding agents how to use the package. The plugin lives in `agent-plugin/` and follows the
[Agent Plugins](https://agent-plugins.org) standard. In Claude Code:

```text
/plugin marketplace add jenreh/appkit-commons
/plugin install appkit-commons@appkit-commons
```

## Documentation

- The [user guide](https://github.com/jenreh/appkit-commons/blob/main/docs/user/index.md) covers installation, configuration, the service registry, secrets, the CLI, the database, the scheduler, web utilities and testing.
- The [developer guide](https://github.com/jenreh/appkit-commons/blob/main/docs/developer/index.md) covers the checkout, the architecture and releases.

## Security

See [SECURITY.md](https://github.com/jenreh/appkit-commons/blob/main/SECURITY.md) for the secure defaults and the checklist to go through before a deployment.

## Branching

See [BRANCHING.md](https://github.com/jenreh/appkit-commons/blob/main/BRANCHING.md) for the repository branch naming policy.
