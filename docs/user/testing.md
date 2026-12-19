# Testing your app

appkit-commons includes a pytest plugin. It gives your tests an empty database
in memory and secrets from the environment.

## Set up

Install the test tools:

```sh
uv add --dev pytest pytest-asyncio faker aiosqlite
```

Add the plugin to the `conftest.py` in your project folder:

```python
pytest_plugins = ["appkit_commons.testing"]
```

The plugin registers settings for an in-memory SQLite database with a test
encryption key, and default Reflex settings. You don't need a configuration
file for them.

## Use a fixture

Name a fixture as an argument of your test.

```python
import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_query(async_session):
    result = await async_session.execute(text("select 1"))

    assert result.scalar() == 1
```

| Fixture | Gives you |
| --- | --- |
| `async_session` | A session on an empty database with the tables of `Base` |
| `async_engine`, `async_session_factory` | The engine and session factory behind it |
| `clean_service_registry` | An empty registry. The old one comes back after the test |
| `mock_secret_provider`, `mock_secrets` | Secrets from the environment |
| `faker_instance`, `temp_dir`, `captured_logs` | Test data, a folder and the log output |

For a Reflex app, `set_public_path_prefix(monkeypatch, "/knai")` serves it below
a path for one test.
