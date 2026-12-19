# Scheduler

A job is a `ScheduledService` with a `job_id`, a trigger and an async
`execute` method.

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


scheduler = PGQueuerScheduler()
scheduler.add_service(Cleanup())
await scheduler.start()
# at shutdown
await scheduler.shutdown()
```

Both backends use the registered `DatabaseConfig` and need PostgreSQL.

| Backend | Extra | Notes |
| --- | --- | --- |
| `APScheduler` | `apscheduler` | Uses APScheduler 4 (pre-release). If it cannot reach the database, it falls back to memory, which only suits a single instance |
| `PGQueuerScheduler` | `pgqueuer` | Converts every trigger to cron, reconnects after a lost connection |

Without its extra, the backend is `None`.

> [!WARNING]
> APScheduler 4.0.0a6 has the advisory `PYSEC-2026-282` (code execution through
> deserialization) and no fixed release. It needs write access to the job store,
> so only the application should be able to write to that database.

## Triggers

`CronTrigger`, `IntervalTrigger` and `CalendarIntervalTrigger` describe when a
job runs. Cron has no seconds, years or ISO weeks, so `PGQueuerScheduler` logs a
warning and ignores them. An interval that cron cannot express is approximated,
also with a warning.
