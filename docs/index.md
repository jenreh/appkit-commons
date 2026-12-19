---
layout: home
hero:
  name: appkit-commons
  text: The base layer of AppKit apps
  tagline: Configuration, secrets, database access and scheduling for Python web applications.
  actions:
    - theme: brand
      text: Get started
      link: /user/
    - theme: alt
      text: Developer guide
      link: /developer/
features:
  - icon: "lucide:settings"
    title: Configuration
    details: Typed settings from YAML profiles and environment variables.
    link: /user/configuration
    linkText: Configure an app
  - icon: "lucide:key-round"
    title: Secrets
    details: "A secret:name value is read from the environment, a keychain or a cloud vault."
    link: /user/secrets
    linkText: Choose a provider
  - icon: "lucide:database"
    title: Database
    details: SQLAlchemy sessions, a generic repository and encrypted columns.
    link: /user/database
    linkText: Store data
  - icon: "lucide:clock"
    title: Scheduler
    details: Recurring jobs on PostgreSQL, with PGQueuer by default or APScheduler.
    link: /user/scheduler
    linkText: Schedule a job
---

<div class="home-row">
<div>

## How it works

You describe your settings as Python classes. The rest of the package uses them.

- Values come from YAML files, the environment and your secret store.
- The service registry holds every section, so any part of your code can ask for it.
- The database sessions and the scheduler find their settings there too.

[Build a first application](user/index.md)

</div>

![YAML files, the environment and the secret store feed the configuration. The service registry passes it to the database and the scheduler, which your application uses](diagrams/overview.svg)

</div>
