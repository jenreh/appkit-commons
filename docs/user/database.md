# Database

## Settings

`DatabaseConfig` sits in `app.database`. It supports `postgresql` and `sqlite`.

| Field | Default | Meaning |
| --- | --- | --- |
| `type` | `postgresql` | `postgresql` or `sqlite` |
| `username`, `password` | `postgres` | Set your own, for example `secret:db-password` |
| `host`, `port` | `localhost`, `5432` | Server |
| `name` | `postgres` | Database name, or the file for SQLite |
| `url` | none | Full URL that replaces the fields above |
| `ssl_mode` | `disable` | PostgreSQL `sslmode` |
| `encryption_key` | empty | Fernet key for `EncryptedString` |
| `pool_size`, `max_overflow`, `pool_recycle` | `10`, `30`, `1800` | Connection pool |
| `echo` | `false` | Logs SQL |

## Sessions

A session commits when the block ends and rolls back on an exception.

```python
from appkit_commons.database.session import get_asyncdb_session, get_session_manager

with get_session_manager().session() as session:
    ...

async with get_asyncdb_session() as session:
    ...
```

The async functions need an async driver in the URL. `postgresql+psycopg`
works for both. For async SQLite, set `url` to `sqlite+aiosqlite:///demo.db`.

## Entities and repositories

`Base` is the declarative base. The `Entity` mixin adds `id`, `created` and
`updated`.

```python
from appkit_commons.database.base_repository import BaseRepository
from appkit_commons.database.entities import Base, EncryptedString, Entity
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column


class Account(Base, Entity):
    __tablename__ = "accounts"

    email: Mapped[str] = mapped_column(unique=True)
    token: Mapped[str] = mapped_column(EncryptedString)


class AccountRepository(BaseRepository[Account, AsyncSession]):
    @property
    def model_class(self) -> type[Account]:
        return Account
```

`BaseRepository` offers `create`, `update`, `save`, `save_all`, `find_by_id`,
`find_all`, `find_all_by_ids`, `exists_by_id`, `count`, `delete_by_id`,
`delete`, `delete_all` and `delete_all_by_ids`. Every method takes the session.
Repository methods flush but do not commit.

## Column types

- `EncryptedString` encrypts a string with Fernet. It needs
  `encryption_key`. Create one with
  `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
  and keep it in your secret store. Data is unreadable without it.
- `ArrayType` is a list. PostgreSQL stores an `ARRAY`, other databases a JSON
  string.
