"""Module entry point for `python -m a11y_stick_mcp` (starts MCP server by default)."""

import sys
from .server import main

if __name__ == "__main__":
    sys.exit(main())
