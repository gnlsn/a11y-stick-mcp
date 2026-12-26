"""Rule registry for keyboard-only, single-switch, and mouth-stick accessibility checks."""

from typing import Dict, List

SEVERITY_PENALTIES: Dict[str, int] = {
    "critical": 18,
    "high": 12,
    "medium": 7,
    "low": 3,
}

RULES: Dict[str, Dict[str, str]] = {
    "NO_KEYBOARD_CLICKABLE": {
        "id": "NO_KEYBOARD_CLICKABLE",
        "severity": "critical",
        "wcag": "2.1.1 Keyboard (A)",
        "title": "Non-interactive element has click handler without keyboard access",
        "fix": "Use a native <button> or <a href>, or add role='button', tabindex='0', and Enter/Space handlers.",
    },
    "POSITIVE_TABINDEX": {
        "id": "POSITIVE_TABINDEX",
        "severity": "high",
        "wcag": "2.4.3 Focus Order (A)",
        "title": "Positive tabindex disrupts natural keyboard navigation order",
        "fix": "Remove positive tabindex values (> 0) and rely on logical DOM order with tabindex='0' or '-1'.",
    },
    "MISSING_BUTTON_NAME": {
        "id": "MISSING_BUTTON_NAME",
        "severity": "critical",
        "wcag": "4.1.2 Name, Role, Value (A)",
        "title": "Button or clickable control has no accessible name",
        "fix": "Provide visible text inside <button>, an aria-label, or an aria-labelledby attribute.",
    },
    "MISSING_IMG_ALT": {
        "id": "MISSING_IMG_ALT",
        "severity": "high",
        "wcag": "1.1.1 Non-text Content (A)",
        "title": "Image is missing an alt attribute",
        "fix": "Add descriptive alt text for informative images, or alt='' for purely decorative images.",
    },
    "MISSING_FORM_LABEL": {
        "id": "MISSING_FORM_LABEL",
        "severity": "high",
        "wcag": "3.3.2 Labels or Instructions (A)",
        "title": "Form control lacks an associated label",
        "fix": "Attach a <label for='id'>, wrap the control inside <label>, or add aria-label/aria-labelledby.",
    },
    "MISSING_SKIP_LINK": {
        "id": "MISSING_SKIP_LINK",
        "severity": "medium",
        "wcag": "2.4.1 Bypass Blocks (A)",
        "title": "Full document lacks a skip-to-main-content link",
        "fix": "Add an anchor such as <a href='#main'>Skip to main content</a> near the top of <body>.",
    },
    "MISSING_HTML_LANG": {
        "id": "MISSING_HTML_LANG",
        "severity": "medium",
        "wcag": "3.1.1 Language of Page (A)",
        "title": "HTML document root is missing a lang attribute",
        "fix": "Set the primary language on <html>, for example <html lang='en'>.",
    },
    "MISSING_DOC_TITLE": {
        "id": "MISSING_DOC_TITLE",
        "severity": "low",
        "wcag": "2.4.2 Page Titled (A)",
        "title": "HTML document is missing a non-empty <title>",
        "fix": "Add a clear, concise <title> inside <head>.",
    },
    "SMALL_INLINE_TARGET": {
        "id": "SMALL_INLINE_TARGET",
        "severity": "medium",
        "wcag": "2.5.8 Target Size Minimum (AA)",
        "title": "Interactive element has an inline width or height below 24px",
        "fix": "Increase the hit target to at least 24x24 CSS px (44x44px recommended for mouth-stick and touch).",
    },
    "AUTOPLAY_MEDIA": {
        "id": "AUTOPLAY_MEDIA",
        "severity": "medium",
        "wcag": "1.4.2 Audio Control (A)",
        "title": "Media element autoplays without muted/controls safety",
        "fix": "Remove autoplay, or provide controls and start muted so users are not forced to scramble to stop audio.",
    },
    "CHORDED_ACCESSKEY": {
        "id": "CHORDED_ACCESSKEY",
        "severity": "medium",
        "wcag": "2.1.4 Character Key Shortcuts (A)",
        "title": "accesskey relies on OS/browser chorded modifier combinations",
        "fix": "Avoid accesskey chords; prefer clear focusable controls or remappable single-key workflows.",
    },
    "MODAL_MISSING_FOCUS_RETURN": {
        "id": "MODAL_MISSING_FOCUS_RETURN",
        "severity": "high",
        "wcag": "2.4.3 Focus Order (A)",
        "title": "Modal or menu overlay does not indicate focus restoration on close",
        "fix": "Use a native <dialog> or capture document.activeElement before opening and call .focus() on the triggering control when closing.",
    },
}


def list_rules() -> List[Dict[str, str]]:
    """Return all registered accessibility rules in deterministic order."""
    return [dict(RULES[k]) for k in sorted(RULES.keys())]
