# Secrets

A configuration value that starts with `secret:` names a secret instead of
holding it:

```yaml
app:
  database:
    password: secret:db-password
```

`BaseConfig` reads the value when the configuration loads. `secret:` without a
name uses the key, here `password`. You can also call
`appkit_commons.configuration.get_secret("db-password")`.

## Providers

`SECRET_PROVIDER` selects the store. `SECRET_NAMESPACE` separates applications
that share a store.

| `SECRET_PROVIDER` | Store | Lookup of `name` with namespace `myapp` | Extra |
| --- | --- | --- | --- |
| `local` (default) | Environment and `.env` | `name`, `NAME`, `-` becomes `_` | none |
| `macos` | macOS Keychain | account `myapp`, service `name` | none |
| `windows` | Windows Credential Manager | target `myapp:name` | `windows` |
| `azure` | Azure Key Vault | `myapp-name`, lowercased | `azure` |
| `appkit_vault` | [appkit-vault](https://github.com/jenreh/appkit-vault) | `myapp-name`, lowercased | `azure` |
| `aws_ssm` | AWS SSM Parameter Store | `/myapp/name` | `aws` |

Without a namespace, `macos` and `windows` use `appkit`, and the other
providers use the plain name. An unknown provider raises `ValueError`, a
missing secret raises `SecretNotFoundError`.

```sh
# .env for Azure, signed in with `az login`
SECRET_PROVIDER=azure
SECRET_NAMESPACE=myapp
AZURE_KEY_VAULT_URL=https://<your-vault>.vault.azure.net/
```

`aws_ssm` uses the default AWS credential chain, for example `AWS_PROFILE`.

## appkit-vault

[appkit-vault](https://github.com/jenreh/appkit-vault) is a local store with the
Azure Key Vault API. Sign in once with `appkit-secrets login`.

| Variable | Meaning |
| --- | --- |
| `APPKIT_VAULT_URL` | Address of the vault, default `https://localhost:8443` |
| `APPKIT_VAULT_CA_BUNDLE` | CA certificate of the vault |
| `APPKIT_VAULT_CONFIG_DIR` | Folder of the login cache, default `~/.config/appkit/vault` |
| `VAULT_ALLOWED_HOSTS` | Extra host names that count as this machine |

Tokens are only sent over HTTPS to this machine or to the hosts in
`VAULT_ALLOWED_HOSTS`.
