# appkit-commons

Shared configuration, secrets, database and scheduling utilities for AppKit apps.
Published on PyPI and used by appkit and other apps.
Usage patterns: agent-plugin/skills/appkit-commons/SKILL.md. Notes: docs/developer/.
`agent-plugin/` is the published agent plugin, not a skill of this repository. Update
it when the public API changes, then run `task skill:sync` to copy it into the
`jenreh-python` plugin.

## Before you write code

- Never guess. If you are unsure about a library, API, tool or behavior, read
  the docs first (Context7 or a matching skill), because training data can be
  out of date. If you still can't confirm it, say so.
- Before you write, change or review Python, load the `python-coding` and
  `python-clean-code` skills. They hold this project's style and design rules.

## Commands

- `task test`: pytest, coverage must stay at 80% or more.
- `task lint`: ruff (rewrites files) and ty.
- Add dependencies with `uv add`, so uv.lock stays in step.

## Things the code doesn't tell you

- The package requires Python 3.14 or newer.
- Optional dependencies are imported lazily or live in their own module. A base
  install must import without the extras.
- Grep sibling projects before you remove or rename public API.
- `appkit_commons` loads `.env` with `override=True` at import. Set
  `PYTHON_DOTENV_DISABLED=1` to use shell variables only.
- Branch names follow BRANCHING.md, because GitHub rejects others.

## Documentation

- Write pages in `docs/` so that [pypress](https://github.com/jenreh/pypress)
  renders them.
- When you add, rename or remove a page, update `nav` and `sidebar` in
  `docs/pypress.json`, because pypress doesn't do it for you.
- Link to files outside `docs/` with their full GitHub URL, because pypress
  serves only `docs/`.
- Use `> [!NOTE]` alerts, not `:::` containers, which GitHub shows as plain
  text. Put `<name>` placeholders in backticks, or they disappear.

## Security

- No credentials or default passwords in code.
- Don't log secret values. Never use f-strings in logger calls.
- Use parameterized SQL.
- In workflows, pass GitHub event data to `run:` through `env:`, to prevent
  script injection.
- Pin actions by SHA, images by version and hooks by frozen SHA.

## Commits and releases

- Write Conventional Commits (`<type>(<scope>): <summary>`), because release
  notes and the version number come from them. A hook and CI check this.
- Mark every breaking change with `!` after the type and add a
  `BREAKING CHANGE: <what breaks>` footer. Breaking means a user of the package
  has to change something: a public name or signature, a setting, an extra, or
  stored data that an older version wrote.
- Release with `task release:build` (see docs/developer/release.md). Run
  `task release:suggest` first and show the user the suggested version. Don't
  write release notes by hand.

## Working style

- Work test-driven for every new behavior and bug fix.
- If an existing test fails, fix the code unless the test contradicts the
  intended behavior.
- Keep diffs small. Update README or docs/ when behavior changes.
