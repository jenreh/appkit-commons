# Scheduler

Run jobs on a schedule, e.g. a cleanup every night. The scheduler needs
PostgreSQL.

![Both backends take the same ScheduledService and keep the schedules in PostgreSQL. PGQueuerScheduler turns the trigger into cron, APScheduler keeps it as it is](../diagrams/scheduler-backends.svg)

## Choose a backend

Use `PGQueuerScheduler` by default. Choose `APScheduler` only if a job needs
something that cron can't express, e.g. an interval in seconds.

| Backend | Extra | Choose it when |
| --- | --- | --- |
| `PGQueuerScheduler` (default) | `pgqueuer` | Minute precision is enough |
| `APScheduler` | `apscheduler` | You need seconds or exact calendar intervals. It uses a pre-release of APScheduler 4 with a [known advisory](#apscheduler-and-security) |

With both backends, each job runs on only one instance of your application.

### Why PGQueuer is the default

- **Stable release.** PGQueuer follows semantic versioning. APScheduler 4 is only
  available as a pre-release, so its API and its tables can still change.
- **Table upgrades.** PGQueuer can upgrade its tables when a new version needs
  other columns or indexes. APScheduler 4 only creates missing tables.
- **Security.** APScheduler 4.0.0a6 has an advisory without a fixed release. See
  [APScheduler and security](#apscheduler-and-security).

The price is precision. PGQueuer uses cron, so a job can run at most once a
minute, and some calendar intervals are only approximated.

APScheduler 3 is a stable release, but it doesn't coordinate several instances.
If four instances of your application share a database, each job runs four times.
That is why `appkit-commons` uses version 4.

### Install the backend

Install the extra of the backend you use. Without its extra, a backend is `None`:

```sh
uv add "appkit-commons[pgqueuer]" "psycopg[binary]"
```

Both backends create their tables when they start. `PGQueuerScheduler` also
upgrades them after an update of PGQueuer. Several instances can start at the same
time, and no table or column is dropped.

The database user therefore needs the right to create and change tables. To keep
that right away from your application, run this with another user before you start
a new version:

```sh
uv run pgq --pg-dsn "postgresql://<user>:<password>@<host>/<database>" upgrade
```

> [!NOTE]
> An upgrade can lock the PGQueuer tables for a while if they hold many rows. Add
> `--plan` to the command to see the changes first.

### Use a connection pooler

The schedulers use PostgreSQL's `LISTEN`, which does not work through a pooler in
transaction mode, such as PgBouncer or the `-pooler` host of Neon. PGQueuer then
logs `Listener health probe 1/3 failed`. Set `listen_host` to the direct host of
the server. The rest of the app keeps using the pooler:

```yaml
app:
  database:
    host: my-db-pooler.example.com
    listen_host: my-db.example.com
```

Port, login and database name stay the same.

## Write a job

A job is a `ScheduledService` with a `job_id`, a trigger and an async `execute`
method.

```python
from appkit_commons.scheduler import CronTrigger, PGQueuerScheduler, ScheduledService


class Cleanup(ScheduledService):
    job_id = "cleanup"
    name = "Nightly cleanup"

    @property
    def trigger(self) -> CronTrigger:
        return CronTrigger(hour=3, minute=0)

    async def execute(self) -> None:
        ...
```

## Start and stop

Start the scheduler when your application starts, and stop it when it ends. It
uses the database settings of your configuration.

```python
scheduler = PGQueuerScheduler()
scheduler.add_service(Cleanup())
await scheduler.start()

# at shutdown
await scheduler.shutdown()
```

## Triggers

| Trigger | Example |
| --- | --- |
| `CronTrigger` | `CronTrigger(hour=3, minute=0)`, every day at 3:00 |
| `IntervalTrigger` | `IntervalTrigger(minutes=5)`, every 5 minutes |
| `CalendarIntervalTrigger` | `CalendarIntervalTrigger(months=1)`, every month at midnight |

> [!IMPORTANT]
> The backends use different time zones. `PGQueuerScheduler` always runs in UTC,
> so `hour=3` means 3:00 UTC. `APScheduler` uses the local time zone of the
> server, or the `timezone` you give to a `CronTrigger` or
> `CalendarIntervalTrigger`.

Set `start_date` on a `CalendarIntervalTrigger` that counts weeks, months or
years. Its day decides when the job runs. Without it, the day you start the
application is used.

`PGQueuerScheduler` turns every trigger into a cron expression. Cron has no
seconds, years or ISO weeks, so the scheduler ignores them and logs a warning.
It also ignores `start_time`, `end_time`, `timezone` and `jitter`, and it
approximates an interval that cron can't express. Both log a warning, but for a
`CalendarIntervalTrigger` the end date and time zone are ignored without one.

## APScheduler and security

If no database settings are registered, `APScheduler` logs an error and keeps its
jobs in memory. Use that only with a single instance of your application. If the
database is configured but can't be reached, `start` raises an exception.

> [!WARNING]
> APScheduler 4.0.0a6 has the advisory `PYSEC-2026-282`, and there is no fixed
> release. Someone who can write to the job database can run code in your
> application. Make sure only your application can write to it.
