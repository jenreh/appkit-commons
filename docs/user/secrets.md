# Secrets

Keep passwords and keys out of your configuration files. Write `secret:` and a
name instead of the value:

```yaml
app:
  database:
    password: secret:db-password
```

The value is read from your secret store when the configuration loads. If you
write `secret:` without a name, the key is the name, here `password`. In code,
call `appkit_commons.configuration.get_secret("db-password")`.

![get_secret reads SECRET_PROVIDER and asks one of six stores. Each store has its own form of the name](../diagrams/secret-lookup.svg)

`secret:` works for the fields of your settings classes and for lists of text. It
is not replaced inside a field of type `dict`.

## Choose a store

Set `SECRET_PROVIDER` to choose the store. If several applications share a
store, give each one its own `SECRET_NAMESPACE`.

| `SECRET_PROVIDER` | Store | Where `db-password` is looked up with namespace `myapp` | Extra |
| --- | --- | --- | --- |
| `local` (default) | Environment and `.env` | `db-password` or `DB_PASSWORD`, no namespace | none |
| `macos` | macOS Keychain | account `myapp`, service `db-password` | none |
| `windows` | Windows Credential Manager | target `myapp:db-password` | `windows` |
| `azure` | Azure Key Vault or [appkit-vault](vault.md) | `myapp-db-password` | `azure` |
| `aws_ssm` | AWS SSM Parameter Store | `/myapp/db-password` | `aws` |
| `postgres` | appkit-vault in PostgreSQL | `myapp-db-password` | `vault` |

`azure` and `postgres` look up the name in lower case. Without a namespace, `macos`
and `windows` use `appkit`, and the other stores use the plain name. An unknown
provider raises `ValueError`, and a missing secret raises `SecretNotFoundError`.

### Names in the environment

A shell variable can't contain `-` or `.`, so `local` also looks for the name in
capital letters with `_` instead. `appkit-secrets env` exports the secrets under
the same names, and `appkit-secrets import-env` finds them in a `.env` file.

| Secret | Variable |
| --- | --- |
| `db-password` | `DB_PASSWORD` |
| `mail.password` | `MAIL_PASSWORD` |

> [!IMPORTANT]
> Don't use two names that differ only in `-`, `.` or `_`, e.g. `db-password` and
> `db.password`. Both become `DB_PASSWORD`, so they would get the same value.

## Add secrets

Use the [`appkit-secrets` command](cli.md) for `macos`, `windows` and `azure`.
For `local`, add a line to `.env`. For `aws_ssm`, use the AWS tools.

## Azure Key Vault

Install the `azure` extra, sign in with `az login`, and set:

```sh
# .env
SECRET_PROVIDER=azure
SECRET_NAMESPACE=myapp
AZURE_KEY_VAULT_URL=https://<your-vault>.vault.azure.net/
```

## appkit-vault

appkit-vault is a vault that runs on your machine for development. Your
application uses it with the same `azure` provider. See
[Local vault](vault.md) to set it up.

### appkit-vault in PostgreSQL

On a server, the application can read the secrets directly from PostgreSQL. No
vault server runs then. Install the `vault` extra and set:

```sh
SECRET_PROVIDER=postgres
VAULT_DATABASE_URL=postgresql://<user>:<password>@<host>/<database>
VAULT_PASSPHRASE_FILE=/run/secrets/vault-passphrase
```

The application only reads. Create the store and add secrets with
`appkit-vault init` and `appkit-vault add`.

## AWS SSM Parameter Store

Install the `aws` extra and set `SECRET_PROVIDER=aws_ssm`. The usual AWS sign-in
applies, e.g. `AWS_PROFILE`.
