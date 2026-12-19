# Local vault

[appkit-vault](https://github.com/jenreh/appkit-vault) runs on your machine and
behaves like Azure Key Vault. Use it for development only. This page describes
version 0.4.0.

Always use it with `SECRET_PROVIDER=azure`. `AZURE_KEY_VAULT_URL` then decides
which vault you use.

| Address | Vault | Sign-in |
| --- | --- | --- |
| `https://localhost:8443` | appkit-vault | `appkit-secrets login` with GitHub |
| `https://<your-vault>.vault.azure.net/` | Azure Key Vault | `az login` |

Your code and configuration stay the same in development and in production.

![The host in the address decides. An Azure host uses az login, this machine uses the GitHub login, and any other address is refused](../diagrams/vault-choice.svg)

## 1. Install the vault

You do this once per machine. First create the GitHub OAuth app and the
`vault.env` file, as described in the vault's
[Get started guide](https://github.com/jenreh/appkit-vault/blob/main/docs/user/index.md).
Then run:

```sh
uv tool install appkit-vault
appkit-vault agent install     # runs the vault in the background
appkit-vault trust             # lets your browsers accept its certificate
uv tool install "appkit-commons[cli,azure]"
```

## 2. Set up your project

Add the `azure` extra:

```sh
uv add "appkit-commons[azure]"
```

Add these lines to `.env`, with your own namespace and path:

```sh
SECRET_PROVIDER=azure
SECRET_NAMESPACE=myapp
AZURE_KEY_VAULT_URL=https://localhost:8443
APPKIT_VAULT_CA_BUNDLE=/Users/<you>/.config/appkit/vault-certs/ca.pem
```

> [!IMPORTANT]
> You need `APPKIT_VAULT_CA_BUNDLE` even after `appkit-vault trust`. That command
> covers your browsers, but Python does not use their list of certificates.

## 3. Sign in and add a secret

The installed `appkit-secrets` command does not read your project's `.env`, so
export the same settings in your terminal first:

```sh
export SECRET_PROVIDER=azure SECRET_NAMESPACE=myapp
export AZURE_KEY_VAULT_URL=https://localhost:8443
export APPKIT_VAULT_CA_BUNDLE="$HOME/.config/appkit/vault-certs/ca.pem"

appkit-secrets login
appkit-secrets add db-password
```

Your application can now read `secret:db-password`. The login is renewed
automatically. When it expires, run `appkit-secrets login` again.

Secret names may hold letters, digits and `-` only. The vault has its own
[command line](https://github.com/jenreh/appkit-vault/blob/main/docs/user/use.md#from-the-command-line),
which does not add the namespace. Use the full name there, e.g.
`appkit-vault add myapp-db-password`.

## Use it from a container

A container reaches your machine under a different name than `localhost`.

1. Set `AZURE_KEY_VAULT_URL` to the
   [address for your container tool](https://github.com/jenreh/appkit-vault/blob/main/docs/user/containers.md#reach-the-vault-from-a-container).
2. Mount `~/.config/appkit/vault-certs` into the container.
3. Point `APPKIT_VAULT_CA_BUNDLE` at the `ca.pem` in that folder.
4. Run `appkit-secrets login` inside the container, because a login belongs to
   one vault address.

> [!IMPORTANT]
> Values in the project's `.env` replace the container's environment variables.
> If the container reads your `.env`, keep your machine's vault address and
> certificate path out of it.

## Upgrade

```sh
uv tool upgrade appkit-vault
appkit-vault agent install     # restarts the vault on the new version
```

## If something does not work

Run `appkit-vault doctor`. It checks the vault and how containers reach it.

## Other settings

| Variable | Meaning |
| --- | --- |
| `APPKIT_VAULT_CA_BUNDLE` | Certificate of the vault. `AZURE_KEY_VAULT_CA_BUNDLE` also works |
| `APPKIT_VAULT_CONFIG_DIR` | Folder that keeps your login, default `~/.config/appkit/vault` |
| `VAULT_ALLOWED_HOSTS` | More host names that count as your machine, separated by commas |

Your login is only sent over HTTPS to your own machine or to the hosts in
`VAULT_ALLOWED_HOSTS`.

> [!NOTE]
> Older setups use `SECRET_PROVIDER=appkit_vault` with `APPKIT_VAULT_URL`. That
> still works, but use `azure` for new setups.
