"""Entry point of `appkit-config`; typer is an optional dependency."""

import sys


def main() -> None:
    try:
        from appkit_commons.cli.config_app import app  # noqa: PLC0415
    except ModuleNotFoundError as exc:
        if exc.name != "typer":
            raise
        sys.stderr.write("appkit-config needs typer. Install 'appkit-commons[cli]'.\n")
        raise SystemExit(1) from exc
    app()


if __name__ == "__main__":
    main()
