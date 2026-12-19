# appkit-secrets CLI

`appkit-secrets` adds, changes and checks the secrets in the macOS Keychain, the
Windows Credential Manager, Azure Key Vault and [appkit-vault](vault.md).

## Install

```sh
uv tool install "appkit-commons[cli,azure]"
```

You can leave out `azure` if you don't use a vault.

## Everyday tasks

```sh
appkit-secrets add db-password        # asks for the value
appkit-secrets update db-password
appkit-secrets delete db-password
appkit-secrets list                   # values are masked
appkit-secrets check                  # is every secret: of the configuration there?
```

In a script, pass the value on standard input. You can't pass it as an argument.

```sh
printf '%s' "$VALUE" | appkit-secrets update db-password --stdin
```

## Choose the store

The command takes the store from `--provider`, then from `SECRET_PROVIDER`, and
otherwise uses the store of your operating system. `--namespace` or
`SECRET_NAMESPACE` sets the namespace. Both options go before the command:

```sh
appkit-secrets --provider macos --namespace myapp list
```

## All commands

| Command | Does |
| --- | --- |
| `add <name>` | Adds a secret. Fails if it exists |
| `update <name>` | Replaces the value of a secret |
| `delete <name>` | Deletes a secret. `--yes` skips the question. `--purge` removes it from a vault for good |
| `list` | Shows names, masked values and dates. `--names-only` shows names |
| `env [<name>...]` | Prints shell exports with the full values, for `SECRET_PROVIDER=local` |
| `check` | Checks the secrets of the profiles in `PROFILES` or `--profiles`. `--all-profiles` checks every file. Exit code 1 if one is missing |
| `import-env` | Copies secrets from a `.env` file into the store |
| `login`, `logout`, `whoami` | Signs in to [appkit-vault](vault.md). `--vault-url` picks another address |
| `completion [<shell>]` | Prints the script for tab completion |

## Move secrets out of .env

`import-env` copies the secrets that your configuration names from `.env` into
the store. It looks at `config.yaml` and at the files of all profiles. Try it
first with `--dry-run`, which changes nothing.

![A secret from the file is imported if the store does not have it. An equal value stays unchanged, and a different one is skipped unless you use --overwrite](../diagrams/import-env.svg)

```sh
appkit-secrets import-env --dry-run
appkit-secrets import-env --prune
```

| Option | Does |
| --- | --- |
| `--env-file` | File to read, default `.env` |
| `--include <name>` | Also imports this name. Tab completion suggests the keys of `.env` that the configuration doesn't name |
| `--overwrite` | Replaces secrets that exist |
| `--dry-run` | Only shows what would happen |
| `--prune` | Removes the lines that are now in the store from the file |
| `--placeholders` | Fills a new vault. Missing names get `change-me`, and the value `@random-key` becomes a new random key |
| `--config-dir` | Folder of the configuration, default `configuration` |

> [!WARNING]
> `--prune` keeps a `.bak` copy of the file, and the copy still holds the
> secrets. Delete it once everything works.

## Tab completion

Let the command set up your current shell, then restart the terminal:

```sh
appkit-secrets --install-completion
```

It writes the script and adds it to your shell's start file.
`--show-completion` prints the script instead.

To set it up yourself, add the line for your shell to its start file.

```sh
eval "$(appkit-secrets completion zsh)"      # ~/.zshrc, after compinit
eval "$(appkit-secrets completion bash)"     # ~/.bashrc
appkit-secrets completion fish | source      # ~/.config/fish/config.fish
appkit-secrets completion powershell | Out-String | Invoke-Expression  # $PROFILE
```
