# Service registry

The service registry is one object that holds the configured objects of your
application. You ask it for an object by its class. appkit-commons uses it for
its own settings, and you can use it for your settings and services.

```python
from appkit_commons.registry import service_registry

mail = service_registry().get(MailConfig)
```

## Why use it

Some code needs another object to do its work, e.g. a function that sends mail
needs the mail settings. That object is a dependency. The code can create the
dependency itself:

```python
def send_welcome(address: str) -> None:
    config = MailConfig(host="smtp.example.com")
    SmtpMailSender(config).send(address, "Welcome")
```

This function decides which server to use and which class sends the mail. To
change either, you have to change the function. A test of the function sends a
real message.

With the registry, the function only asks for what it needs:

```python
def send_welcome(address: str) -> None:
    service_registry().get(MailSender).send(address, "Welcome")
```

Another part of the application decides which object it gets. This is called
dependency injection, and it has these benefits.

- **Loose coupling.** The function knows the `MailSender` interface. It does not
  know the class behind it, so you can replace that class without changing the
  function.
- **One place for setup.** You create and connect your objects when the
  application starts. You don't have to search the code to find out which
  settings are used.
- **Configuration read once.** The files, variables and secrets are read at
  startup. Every caller then gets the same object.
- **Reusable libraries.** A library can ask for its own settings class. It does
  not need to import your application, which it cannot know about. The database
  module of appkit-commons gets `DatabaseConfig` this way.
- **Simple tests.** A test registers a fake object and leaves the code under
  test as it is.

## Set it up

First, describe what your code needs as an abstract class. Then write the class
that does the work. It receives its settings as an argument.

```python
from abc import ABC, abstractmethod

from appkit_commons.configuration.base import BaseConfig


class MailConfig(BaseConfig):
    host: str = "localhost"


class MailSender(ABC):
    @abstractmethod
    def send(self, address: str, subject: str) -> None: ...


class SmtpMailSender(MailSender):
    def __init__(self, config: MailConfig) -> None:
        self._config = config

    def send(self, address: str, subject: str) -> None:
        print(f"{self._config.host}: {subject} to {address}")
```

Second, connect the objects in one function that runs at startup. `AppConfig` is
your settings class with a `mail: MailConfig` field, as shown in
[Configuration](configuration.md#add-your-own-settings).

```python
def bootstrap() -> None:
    registry = service_registry()
    registry.configure(AppConfig)
    registry.register_as(MailSender, SmtpMailSender(registry.get(MailConfig)))
```

Call `bootstrap()` before the rest of your application runs.

The registry does not create services or their dependencies for you. You create
each object and register it, so you can read in `bootstrap` how the application
is put together.

## Which settings are registered

`configure` registers the `Configuration` object and every settings object
inside it, including nested ones. Each is stored under its own class.

```python
class AppConfig(ApplicationConfig):
    mail: MailConfig = MailConfig()


service_registry().configure(AppConfig)

service_registry().get(AppConfig)        # the app section
service_registry().get(MailConfig)       # the mail section
service_registry().get(DatabaseConfig)   # app.database, if you set it
```

Keep these rules in mind.

- The class has to match exactly. `get(ApplicationConfig)` raises `KeyError` if
  you configured `AppConfig`.
- `configure` does not replace a section class that is already registered. If
  two sections use the same class, you get the first one. Give each section its
  own class.

## Methods

| Method | Does |
| --- | --- |
| `configure(cls)` | Loads the configuration and registers its sections |
| `register(obj)` | Stores the object under its own class |
| `register_as(cls, obj)` | Stores the object under another class, e.g. an interface |
| `get(cls)` | Returns the object, or raises `KeyError` |
| `has(cls)` | Tells you whether an object is registered |
| `unregister(cls)` | Removes one object |
| `list_registered()` | Returns the registered classes |
| `clear()` | Removes all objects |

`register` and `register_as` replace an existing object and log a warning.

## Use it well

- Call `get` inside functions, not when a module is imported. At import time the
  application may not have registered anything yet.
- Pass dependencies to a class through its constructor, as `SmtpMailSender` does.
  Use the registry where the objects are connected and at entry points, e.g. a
  request handler or a scheduled job.
- Register objects that live as long as the application. Do not register a
  database session or other data of a single request, because all requests share
  the registry.

## Replace a service in a test

The [testing plugin](testing.md) has a `clean_service_registry` fixture. It gives
a test an empty registry and restores the old content afterwards.

```python
class FakeMailSender(MailSender):
    def __init__(self) -> None:
        self.sent: list[str] = []

    def send(self, address: str, subject: str) -> None:
        self.sent.append(address)


def test_send_welcome(clean_service_registry):
    fake = FakeMailSender()
    clean_service_registry.register_as(MailSender, fake)

    send_welcome("a@example.com")

    assert fake.sent == ["a@example.com"]
```
