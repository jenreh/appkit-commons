# Database

appkit-commons gives you database sessions, a base class for tables and a
repository for the usual reads and writes. It supports PostgreSQL and SQLite.

## Connect

Set the connection in `app.database`.

```yaml
app:
  database:
    host: localhost
    name: myapp
    username: myapp
    password: secret:db-password
```

| Field | Default | Meaning |
| --- | --- | --- |
| `type` | `postgresql` | `postgresql` or `sqlite` |
| `username`, `password` | `postgres` | Set your own |
| `host`, `port` | `localhost`, `5432` | Database server |
| `name` | `postgres` | Database name, or the file for SQLite |
| `ssl_mode` | `disable` | PostgreSQL `sslmode` |
| `url` | none | Full URL, used instead of the address, name, login and `ssl_mode` |
| `encryption_key` | empty | Key for [encrypted columns](#encrypt-a-column) |
| `pool_size`, `max_overflow`, `pool_recycle` | `10`, `30`, `1800` | Connection pool |
| `echo` | `false` | Logs every SQL statement |

The connection pool fields and `echo` only apply to PostgreSQL.

## Open a session

A session saves your changes when the block ends. It undoes them if an exception
is raised.

![The session manager reads DatabaseConfig once and opens a session for each with block. The block ends with a commit, or with a rollback after an exception](../diagrams/database-session.svg)

```python
from appkit_commons.database.session import get_asyncdb_session, get_session_manager

with get_session_manager().session() as session:
    ...

async with get_asyncdb_session() as session:
    ...
```

Async sessions need an async driver. `postgresql+psycopg`, the default for
PostgreSQL, works for both. For async SQLite, install `aiosqlite` and set both
`type` and `url`:

```yaml
app:
  database:
    type: sqlite
    url: sqlite+aiosqlite:///demo.db
```

With this URL only `get_asyncdb_session` works. Without it, SQLite only works with
`get_session_manager`.

## Define a table

Derive from `Base` and `Entity`. `Entity` adds the columns `id`, `created` and
`updated`. A repository then reads and writes the table.

```python
from appkit_commons.database.base_repository import BaseRepository
from appkit_commons.database.entities import Base, Entity
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column


class Account(Base, Entity):
    __tablename__ = "accounts"

    email: Mapped[str] = mapped_column(unique=True)


class AccountRepository(BaseRepository[Account, AsyncSession]):
    @property
    def model_class(self) -> type[Account]:
        return Account
```

appkit-commons does not create the table in the database. Use a migration tool
such as Alembic for that.

## Read and write

Every repository method takes the session.

```python
accounts = AccountRepository()

async with get_asyncdb_session() as session:
    account = await accounts.create(session, Account(email="a@example.com"))
    same = await accounts.find_by_id(session, account.id)
```

| To | Methods |
| --- | --- |
| Write | `create`, `update`, `save`, `save_all` |
| Read | `find_by_id`, `find_all`, `find_all_by_ids`, `exists_by_id`, `count` |
| Delete | `delete_by_id`, `delete`, `delete_all`, `delete_all_by_ids` |

The methods don't commit. The session does that when its block ends.

## Encrypt a column

Use `EncryptedString` for values such as tokens. They are stored encrypted.

```python
from appkit_commons.database.entities import EncryptedString

token: Mapped[str] = mapped_column(EncryptedString)
```

It needs an `encryption_key`. Create one with:

```sh
uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Keep the key in your [secret store](secrets.md), and set
`encryption_key: secret:db-encryption-key`.

> [!CAUTION]
> If you lose the key, you can't read the encrypted data any more.

## Store a list

`ArrayType` holds a list. PostgreSQL stores it as an `ARRAY`, and other
databases store it as a JSON string.
