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
    details: Recurring jobs with APScheduler or PGQueuer on PostgreSQL.
    link: /user/scheduler
    linkText: Schedule a job
---
