# Web utilities

Helpers for web applications. Use the parts you need.

## Secure the responses

![The proxy sends X-Forwarded-Proto, ForceHTTPSMiddleware sets the scheme, and SecurityHeadersMiddleware adds its headers to the response](../diagrams/middleware-path.svg)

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

- `SecurityHeadersMiddleware` adds the usual security headers. They are
  `nosniff`, a referrer policy, `frame-ancestors 'self'`, a permissions policy,
  a cross-origin opener policy and, on HTTPS, HSTS. A header that your route sets
  itself is kept.
- `ForceHTTPSMiddleware` treats a request as HTTPS when a proxy sends
  `X-Forwarded-Proto: https`.

> [!IMPORTANT]
> If clients can reach the app without the proxy, set `FORWARDED_ALLOW_IPS` to
> the addresses of your proxies, separated by commas. Use single addresses, not
> network ranges. Otherwise a client can fake the header.

## Check a URL before you fetch it

Call `assert_public_http_url` for a URL that someone else chose. It raises
`UnsafeURLError` for private addresses, for anything but HTTP and HTTPS, for URLs
with a user name or password, and for names that can't be resolved.

```python
from appkit_commons.net import assert_public_http_url

await assert_public_http_url(url)
```

The address behind a name can change between this check and your request. So
also turn off redirects in your HTTP client, and limit outgoing traffic in your
network.

## Hash passwords

```python
from appkit_commons.security import check_password_hash, generate_password_hash

stored = generate_password_hash(password)  # uses scrypt
check_password_hash(stored, password)
```

## Serve the app below a path

Several apps can share one domain, e.g. `https://example.com/knai`. Set this
path as `frontend_path` in Reflex. Then use these functions from
`appkit_commons.public_path` for links that Reflex does not handle itself.
Without Reflex, the path is empty.

| Call | Returns with the path `/knai` |
| --- | --- |
| `public_path("/login")` | `/knai/login` |
| `strip_public_prefix("/knai/login")` | `/login` |
| `public_url("https://example.com", "/login")` | `https://example.com/knai/login` |
| `default_session_cookie_name()` | `knai_session` |
