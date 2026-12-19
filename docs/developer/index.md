# Developer guide

## Set up

You need [uv](https://docs.astral.sh/uv/) and [Task](https://taskfile.dev).
The dev container has both.

```sh
task init
task test
task lint
```

`task --list` shows all commands. `task pre-commit` runs every hook, including
the secret scan.

## Rules

- Support Python 3.13. Development uses 3.14.
- Coverage stays at 80% or more.
- A base install imports without the extras.
- Commits follow Conventional Commits, branch names follow
  [BRANCHING.md](https://github.com/jenreh/appkit-commons/blob/main/BRANCHING.md).

## Preview the documentation

The pages are rendered by [pypress](https://github.com/jenreh/pypress). Install it
as described in its repository, then run `pypress docs`. Update
`docs/pypress.json` when you add a page.

The diagrams are plain SVG files in `docs/diagrams/`. Edit them by hand, and check
them in light and dark mode. When you change the code they show, update them too.

## History

The package was developed in [appkit](https://github.com/jenreh/appkit) under
`components/appkit-commons` and moved here with its history.
