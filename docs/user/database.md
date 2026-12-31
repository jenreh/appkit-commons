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
| `listen_host` | none | Direct server host for the [scheduler](scheduler.md#use-a-connection-pooler), if `host` is a pooler |
| `name` | `postgres` | Database name, or the file for SQLite |
| `ssl_mode` | `disable` | PostgreSQL `sslmode` |
| `url` | none | Full URL, used instead of the address, name, login and `ssl_mode` |
| `encryption_key` | empty | Key for [encrypted columns](#encrypt-a-column) |
| `search_path` | none | Schemas in which PostgreSQL looks for tables, e.g. `[public, myapp]` |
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
`updated`.

```python
from appkit_commons.database.entities import Base, Entity
from sqlalchemy.orm import Mapped, mapped_column


class Account(Base, Entity):
    __tablename__ = "accounts"

    email: Mapped[str] = mapped_column(unique=True)
    active: Mapped[bool] = mapped_column(default=True)
```

appkit-commons does not create the table in the database. Use a migration tool
such as Alembic for that.

## Repositories

A repository is an object that reads and writes one kind of entity. It holds all
database queries for that entity. The rest of your code calls methods such as
`find_by_email` and does not build SQL statements.

This gives you the following.

- You find every query for a table in one class.
- A change to the table only changes its repository, as long as the method names
  and results stay the same.
- You don't write the usual read and write methods again, because
  `BaseRepository` has them.
- A test can replace the repository with a fake object.

### Create a repository

Derive from `BaseRepository`, name the entity and session types, and return the
entity class from `model_class`.

```python
from appkit_commons.database.base_repository import BaseRepository
from sqlalchemy.ext.asyncio import AsyncSession


class AccountRepository(BaseRepository[Account, AsyncSession]):
    @property
    def model_class(self) -> type[Account]:
        return Account


account_repository = AccountRepository()
```

A repository keeps no data, so one object is enough for the whole application.
Repositories are asynchronous and need an [async session](#open-a-session).

### Use the built-in methods

Every method takes the session as its first argument.

```python
async with get_asyncdb_session() as session:
    account = await account_repository.create(session, Account(email="a@example.com"))
    same = await account_repository.find_by_id(session, account.id)
```

| Method | Does |
| --- | --- |
| `create` | Inserts a new entity and returns it with its `id` |
| `update` | Changes an existing entity. Raises `ValueError` without a known `id` |
| `save` | Updates the entity if its `id` exists, and creates it otherwise |
| `save_all` | Does the same as `save` for a list |
| `find_by_id` | Returns the entity, or `None` |
| `find_all`, `find_all_by_ids` | Return a list |
| `exists_by_id`, `count` | Return `True` or `False`, and the number of rows |
| `delete_by_id`, `delete` | Delete one entity. Return `False` if it does not exist |
| `delete_all`, `delete_all_by_ids` | Delete many rows and return how many |

`update` copies only the values that are set on the object you pass. This changes
the email and keeps `active` as it is:

```python
await account_repository.update(session, Account(id=1, email="b@example.com"))
```

`delete_all` and `delete_all_by_ids` run a single `DELETE` statement, so they do
not load the entities first.

### Add your own queries

Write a method for each question your application asks. Use SQLAlchemy's
`select`.

```python
from sqlalchemy import select


class AccountRepository(BaseRepository[Account, AsyncSession]):
    @property
    def model_class(self) -> type[Account]:
        return Account

    async def find_by_email(
        self, session: AsyncSession, email: str
    ) -> Account | None:
        result = await session.execute(select(Account).where(Account.email == email))
        return result.scalars().first()

    async def find_all_active(self, session: AsyncSession) -> list[Account]:
        result = await session.execute(select(Account).where(Account.active))
        return list(result.scalars().all())
```

`find_all` returns every row. For a large table, add a method with `limit` and
`offset`.

### Group changes in one transaction

Repository methods send your changes to the database but do not commit them. The
code that opens the session decides what belongs together. All calls in one
`with` block are saved together, or not at all.

```python
async def register_account(email: str) -> Account:
    async with get_asyncdb_session() as session:
        if await account_repository.find_by_email(session, email):
            raise ValueError("The email address is already in use")

        account = await account_repository.create(session, Account(email=email))
        await audit_repository.create(session, AuditEntry(account_id=account.id))
        return account
```

Here `audit_repository` is a second repository, built the same way. If it fails,
the new account is not saved either. You can still use the returned object after
the block, because it keeps its values.

Put rules such as the email check in a function like this one, often called a
service. Keep the repository limited to reading and writing.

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
