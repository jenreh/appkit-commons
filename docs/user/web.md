# Web utilities

## Middleware

`appkit_commons.middleware` has two ASGI middlewares.

```python
from appkit_commons.middleware import (
    ForceHTTPSMiddleware,
    SecurityHeadersMiddleware,
    trusted_proxy_hosts_from_env,
)

app = ForceHTTPSMiddleware(
    SecurityHeadersMiddleware(app), trusted_hosts=trusted_proxy_hosts_from_env()
)
```

- `ForceHTTPSMiddleware` sets the scheme to `https` when a proxy sends
  `X-Forwarded-Proto: https`. Set `FORWARDED_ALLOW_IPS` to the proxy addresses
  if clients can reach the app directly, or they can fake the header.
- `SecurityHeadersMiddleware` adds `nosniff`, a referrer policy,
  `frame-ancestors 'self'`, a permissions policy and, on HTTPS, HSTS.

## Requests to foreign URLs

Call `assert_public_http_url` before you fetch a URL that someone else chose. It
raises `UnsafeURLError` for other schemes and for private addresses.

```python
from appkit_commons.net import assert_public_http_url

await assert_public_http_url(url)
```

Also turn redirects off in your HTTP client, and restrict egress in the network,
because DNS can change between the check and the request.

## Passwords

```python
from appkit_commons.security import check_password_hash, generate_password_hash

stored = generate_password_hash(password)  # scrypt
check_password_hash(stored, password)
```

## Path prefix

`appkit_commons.public_path` supports an app that is served below a prefix such
as `/knai`. The prefix is Reflex's `frontend_path`. Without Reflex it is empty.

| Function | Returns |
| --- | --- |
| `public_path("/login")` | `/knai/login` |
| `strip_public_prefix("/knai/login")` | `/login` |
| `public_url("https://example.com", "/login")` | `https://example.com/knai/login` |
| `default_session_cookie_name()` | `knai_session` |

## OpenAI clients

With the `openai` extra, `OpenAIClientService` builds `AsyncOpenAI` clients for
OpenAI and Azure OpenAI.

```python
from appkit_commons.ai.openai_client_service import OpenAIClientService

client = OpenAIClientService(api_key=key).create_client()
```
