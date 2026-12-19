# Architecture

| Module | Responsibility |
| --- | --- |
| `configuration` | Settings classes, YAML profiles, logging and secret providers |
| `configuration/secret_backends` | One backend per secret store |
| `cli` | `appkit-secrets` |
| `database` | Settings, sessions, base entities, column types, repository |
| `scheduler` | Triggers, jobs and the two backends |
| `registry` | Service registry |
| `middleware`, `net`, `security`, `public_path`, `roles` | Web utilities |
| `ai` | OpenAI client factory |
| `testing` | pytest plugin for this package and its users |

## Dependencies point inward

appkit-commons does not import the packages that use it. Where it needs
something from them, it defines a protocol and reads the implementation from
the registry, as `AiModelResolver` does. The one exception is
`testing`, which registers the `appkit-user` settings when that package is
installed.

Reflex is optional and imported inside the functions that need it.

## Import side effects

Importing `appkit_commons` loads `.env`, and `SECRET_PROVIDER` is used by
`BaseConfig` while it validates. Code that changes the environment has to do so
before it creates the settings.
