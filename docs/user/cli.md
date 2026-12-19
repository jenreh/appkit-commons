# appkit-secrets CLI

The command manages secrets in the macOS Keychain, the Windows Credential
Manager, Azure Key Vault and appkit-vault. Install it with the `cli` extra, and
add `azure` for the two vaults.

```sh
uv tool install "appkit-commons[cli,azure]"
```

The store is `--provider`, else `SECRET_PROVIDER`, else the store of your
operating system. `--namespace` or `SECRET_NAMESPACE` sets the namespace. Both
options come before the command:

```sh
appkit-secrets --provider macos --namespace myapp list
```

| Command | Does |
| --- | --- |
| `add <name>` | Adds a secret, prompts for the value, fails if it exists |
| `update <name>` | Replaces the value of a secret |
| `delete <name>` | Deletes a secret. `--yes` skips the question, `--purge` removes it from a vault for good |
| `list` | Shows names, masked values and dates. `--names-only` for names |
| `env [<name>...]` | Prints shell exports for `SECRET_PROVIDER=local` |
| `check` | Checks that every `secret:` of the configuration exists, exit code 1 if not |
| `import-env` | Copies the referenced secrets from a dotenv file into the store |
| `login`, `logout`, `whoami` | Sign-in to appkit-vault |
| `completion [<shell>]` | Prints the completion script |

`add` and `update` read the value from stdin with `--stdin`. Values are never
passed as arguments. Only `env` prints them in full.

```sh
printf '%s' "$VALUE" | appkit-secrets update db-password --stdin
eval "$(appkit-secrets env)"
PROFILES=local appkit-secrets check
```

## Import a dotenv file

```sh
appkit-secrets import-env --dry-run
appkit-secrets import-env --prune
```

| Option | Does |
| --- | --- |
| `--env-file` | File to read, default `.env` |
| `--include <name>` | Also imports this name |
| `--overwrite` | Replaces existing secrets |
| `--dry-run` | Only shows what would happen |
| `--prune` | Removes imported lines and keeps a `.bak` copy, which still holds the secrets |
| `--placeholders` | Seeds a fresh vault: missing names get `change-me` |

## Shell completion

```sh
eval "$(appkit-secrets completion zsh)"      # ~/.zshrc, after compinit
eval "$(appkit-secrets completion bash)"     # ~/.bashrc
appkit-secrets completion fish | source      # ~/.config/fish/config.fish
```
