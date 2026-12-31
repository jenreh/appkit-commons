# Architecture

![The scheduler uses the database module and the registry, the database module uses the registry and the configuration, and the command line uses only the configuration](../diagrams/modules.svg)

| Module | Responsibility |
| --- | --- |
| `configuration` | Settings classes, YAML profiles, logging and secret providers |
| `configuration/parts` | Settings of the host or one app, and the names of their secrets |
| `configuration/store` | Settings in PostgreSQL |
| `configuration/importing` | Checks settings before they are stored |
| `configuration/secret_backends` | One backend per secret store |
| `cli` | `appkit-secrets` and `appkit-config` |
| `database` | Settings, sessions, base entities, column types, repository |
| `scheduler` | Triggers, jobs and the two backends |
| `registry` | Service registry |
| `middleware`, `net`, `security`, `roles` | Web utilities |
| `testing` | pytest plugin for this package and its users |

## Dependencies point inward

appkit-commons does not import the packages that use it. The one exception is
`testing`, which registers the `appkit-user` settings when that package is
installed.

Inside the package, `configuration` and `database` depend on each other.
`ApplicationConfig` has a `DatabaseConfig` field, and `DatabaseConfig` derives
from `BaseConfig`. `registry` imports the configuration only inside `configure`,
so it can be imported first. `testing` is not in the picture. It uses
`configuration`, `database` and `registry`.

Reflex is optional and imported inside the functions that need it.

## Startup order

![Importing the package loads .env, configure reads the sources and secrets, the registry holds the sections, and the first session creates the engine](../diagrams/startup.svg)

- Importing `appkit_commons` loads `.env` and sets the `configuration` folder to
  the one in the current folder. Changing the folder later has no effect.
- `load_part` sets a context variable while it builds the settings of one part.
  `BaseConfig` reads it to choose the sources and the names of the secrets, because
  nested settings do not know their part.
- `BaseConfig` uses `SECRET_PROVIDER` while it validates. Code that changes the
  environment has to do so before it creates the settings.
- The session managers and the vault clients are created on first use and then
  kept. A `DatabaseConfig` registered later does not change them.
