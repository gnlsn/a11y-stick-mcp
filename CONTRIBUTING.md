# Contributing to a11y-stick-mcp

Thank you for helping AI coding agents ship accessible web apps!

## Principles

1. **Zero mandatory dependencies:** Keep the core strictly on Python's standard library so developers can trust and run it anywhere.
2. **Actionable fixes:** Every rule should include a clear WCAG 2.2 mapping and practical remediation advice.
3. **Motor/keyboard first:** Prioritize barriers that block mouth-stick, single-switch, and keyboard-only users.

## Running Tests Locally

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```
