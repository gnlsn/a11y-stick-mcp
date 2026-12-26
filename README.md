# a11y-stick-mcp

> **Zero-dependency MCP server & CLI that audits HTML and web apps for keyboard-only, single-switch, and mouth-stick accessibility (WCAG 2.2).**
> Built by **Real StickMan (`@0xstickman`)**, paralyzed from the neck down for 20 years and navigating the web every day with a wooden stick in his mouth.

## Why `a11y-stick-mcp` Exists

AI coding agents ship thousands of websites and dashboards every day, yet most generated UIs quietly lock out motor-disabled users: clickable `<div>` elements with no keyboard handler, tiny `<24px` buttons, broken `tabindex` order, missing form labels, and chorded `accesskey` traps.

Plug `a11y-stick-mcp` into **Claude Code**, **Claude Desktop**, **OpenAI Codex**, or your CI pipeline so your AI agent catches and fixes motor/keyboard barriers *before* shipping.

- **Zero external dependencies:** Pure Python 3.9+ standard library (`html.parser` + JSON-RPC 2.0 over stdio).
- **Real MCP server:** Works with both `Content-Length` framed and newline-delimited JSON-RPC 2.0 transports.
- **12 focused WCAG 2.2 rules:** Every finding includes line number, severity, WCAG criterion, snippet, and exact fix guidance.
- **Dual mode:** Run inside your AI agent via MCP (`a11y-stick-mcp`) or directly in terminal / CI (`a11y-stick audit . --fail-below 90`).

## Quickstart

Install locally in editable mode:

```bash
pip install -e .
```

### Connect to Claude Code / Claude Desktop / OpenAI Codex (MCP)

Add this server entry to your MCP config:

```json
{
  "mcpServers": {
    "a11y-stick": {
      "command": "a11y-stick-mcp"
    }
  }
}
```

Or without installing scripts globally:

```json
{
  "mcpServers": {
    "a11y-stick": {
      "command": "python",
      "args": ["-m", "a11y_stick_mcp"],
      "env": { "PYTHONPATH": "/path/to/a11y-stick-mcp/src" }
    }
  }
}
```

Exposed MCP tools:
- `audit_html`: Audit raw HTML strings and return `score` (0-100), `grade` (A-F), and fixes.
- `audit_path`: Audit a file or recursively scan a directory (`.html`, `.htm`, `.xhtml`, `.vue`, `.jsx`, `.tsx`).
- `list_rules`: Return all 12 built-in rules with WCAG 2.2 mappings.

### Standalone CLI Usage

```bash
# Audit a file or project folder
a11y-stick audit ./src

# Machine-readable JSON output
a11y-stick audit ./public --json

# Fail CI if accessibility score drops below 90
a11y-stick audit ./public --fail-below 90

# List all built-in rules
a11y-stick rules

# Start MCP stdio server directly
a11y-stick serve
```

## Built-in Accessibility Rules (12)

| Rule ID | Severity | WCAG 2.2 | What It Catches |
| --- | --- | --- | --- |
| `NO_KEYBOARD_CLICKABLE` | Critical | 2.1.1 Keyboard (A) | Clickable non-native tags (`<div>`, `<span>`) without keyboard support |
| `MISSING_BUTTON_NAME` | Critical | 4.1.2 Name, Role, Value (A) | Buttons with no visible text, `aria-label`, or image `alt` |
| `POSITIVE_TABINDEX` | High | 2.4.3 Focus Order (A) | Positive `tabindex` values that scramble tab order |
| `MODAL_MISSING_FOCUS_RETURN` | High | 2.4.3 Focus Order (A) | Custom modal/menu overlays (`role="dialog"`, `role="menu"`, `aria-modal="true"`) that do not restore focus to the triggering control on close |
| `MISSING_IMG_ALT` | High | 1.1.1 Non-text Content (A) | Images missing an `alt` attribute |
| `MISSING_FORM_LABEL` | High | 3.3.2 Labels or Instructions (A) | Inputs/selects/textareas without `<label>` or ARIA label |
| `MISSING_SKIP_LINK` | Medium | 2.4.1 Bypass Blocks (A) | Full HTML docs without an anchor skip link |
| `MISSING_HTML_LANG` | Medium | 3.1.1 Language of Page (A) | `<html>` missing `lang` |
| `SMALL_INLINE_TARGET` | Medium | 2.5.8 Target Size Minimum (AA) | Inline interactive target below `24px` |
| `AUTOPLAY_MEDIA` | Medium | 1.4.2 Audio Control (A) | Autoplaying `<audio>`/`<video>` without `muted` + `controls` |
| `CHORDED_ACCESSKEY` | Medium | 2.1.4 Character Key Shortcuts (A) | `accesskey` attributes requiring modifier chords |
| `MISSING_DOC_TITLE` | Low | 2.4.2 Page Titled (A) | Document missing a non-empty `<title>` |

## Running Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Companion Project

Pairs naturally with [`onekey-cli`](https://github.com/gnlsn/onekey-cli) (single-key accessibility layer for AI coding CLIs and terminals).

## Author & License

Created by **GunaL Sen (`@0xstickman`)**, Founder of `@Stick_Dao`.
Licensed under the **MIT License**. See [LICENSE](LICENSE).
