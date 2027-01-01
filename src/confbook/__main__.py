"""Allow ``python -m confbook`` as an alias for the ``confbook`` CLI."""

from confbook.cli import main

if __name__ == "__main__":
    raise SystemExit(main())