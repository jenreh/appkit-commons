# Testing your app

`appkit_commons.testing` is a pytest plugin. Install its requirements as
development dependencies:

```sh
uv add --dev pytest pytest-asyncio faker aiosqlite
```

Register it in the root `conftest.py`:

```python
pytest_plugins = ["appkit_commons.testing"]
```

Importing it registers an in-memory SQLite `DatabaseConfig` with a test key and
a `ReflexConfig`.

| Fixture | Gives |
| --- | --- |
| `async_engine`, `async_session_factory`, `async_session` | SQLite database with the tables of `Base` |
| `clean_service_registry` | Empty registry, restored after the test |
| `mock_secret_provider`, `mock_secrets` | Secrets from the environment |
| `faker_instance`, `temp_dir`, `captured_logs` | Test data, folder and log capture |

`set_public_path_prefix` needs Reflex.
