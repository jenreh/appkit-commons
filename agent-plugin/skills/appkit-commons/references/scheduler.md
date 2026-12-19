# Scheduler

Read this when adding a scheduled or recurring job.

Two backends. Both need PostgreSQL and run each job on only one node.

- `PGQueuerScheduler` (`pgqueuer` extra): the default, because it is a stable release, upgrades its own tables and has no open advisory. Minute precision, always UTC.
- `APScheduler` (`apscheduler` extra): only for seconds or exact calendar intervals. Pre-release with an open advisory (`PYSEC-2026-282`).

### Define a scheduled service

```python
from appkit_commons.scheduler import ScheduledService, CronTrigger, IntervalTrigger
from appkit_commons.database.session import get_asyncdb_session


class NightlyCleanupService(ScheduledService):
    job_id = "nightly_cleanup"
    name = "Nightly Cleanup"

    @property
    def trigger(self) -> CronTrigger:
        return CronTrigger(hour=2, minute=0)

    async def execute(self, *args, **kwargs) -> None:
        async with get_asyncdb_session() as session:
            await my_entity_repo.delete_old_items(session)
```

### Trigger types

```python
# Cron — standard cron fields, all optional (default *)
CronTrigger(hour=2, minute=30)  # daily at 02:30
CronTrigger(day_of_week="mon", hour=9)  # every Monday 09:00
CronTrigger(minute="*/15")  # every 15 minutes

# Fixed interval
IntervalTrigger(minutes=5)  # every 5 minutes
IntervalTrigger(hours=1, minutes=30)  # every 90 minutes

# Calendar interval (month/year-aware)
from datetime import date

from appkit_commons.scheduler import CalendarIntervalTrigger

CalendarIntervalTrigger(months=1, start_date=date(2026, 1, 1))  # 1st of each month
```

### Register and start

```python
from appkit_commons.scheduler import PGQueuerScheduler

scheduler = PGQueuerScheduler()
scheduler.add_service(NightlyCleanupService())
service_registry().register(scheduler)

# In app lifespan:
await scheduler.start()

# On shutdown:
await scheduler.shutdown()
```

Both backends read `DatabaseConfig` and create their tables on start. `PGQueuerScheduler` also upgrades its tables and turns every trigger into cron: seconds, `start_time`, `end_time` and `timezone` are ignored.
