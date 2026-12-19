# Release

The version and the release notes come from the Conventional Commits.

```sh
task release:suggest
task release:build
```

`release:build` bumps the version, commits, pushes and creates a GitHub
release. The workflow `05_publish_to_pypi.yml` then tests, builds and publishes
to PyPI.

## Set up trusted publishing once

On PyPI, open the `appkit-commons` project, choose **Publishing** and add a
GitHub publisher:

| Field | Value |
| --- | --- |
| Owner | `jenreh` |
| Repository | `appkit-commons` |
| Workflow | `05_publish_to_pypi.yml` |
| Environment | `pypi` |

Create the environment `pypi` in the GitHub repository settings, and remove the
old publisher of the appkit repository.

> [!NOTE]
> Pushing to the default branch needs the bypass of the ruleset described in
> [BRANCHING.md](https://github.com/jenreh/appkit-commons/blob/main/BRANCHING.md).
