"""Pure-stdlib static HTML auditor for keyboard-only and mouth-stick accessibility."""

from html.parser import HTMLParser
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from .rules import RULES, SEVERITY_PENALTIES

NON_NATIVE_INTERACTIVE = {"div", "span", "p", "li", "td", "th", "img", "svg", "i", "b", "section", "article"}
FORM_TAGS = {"input", "select", "textarea"}
EXEMPT_INPUT_TYPES = {"hidden", "submit", "reset", "button", "image"}
SUPPORTED_EXTENSIONS = {".html", ".htm", ".xhtml", ".vue", ".jsx", ".tsx"}

PX_DIM_RE = re.compile(r"\b(width|height|min-width|min-height)\s*:\s*(\d+(?:\.\d+)?)px", re.IGNORECASE)
MODAL_ROLES = {"dialog", "alertdialog", "menu"}
FOCUS_RETURN_ATTRS = {
    "data-return-focus",
    "data-focus-return",
    "data-restore-focus",
    "data-trigger-id",
    "oncloseautofocus",
    "onrequestclose",
}
FOCUS_RETURN_INLINE_RE = re.compile(r"(\.focus\s*\(|returnFocus|restoreFocus|onCloseAutoFocus)", re.IGNORECASE)
FOCUS_RETURN_SCRIPT_RE = re.compile(
    r"(returnFocus|restoreFocus|onCloseAutoFocus|(activeElement|previousFocus|lastFocused|trigger|opener)[\s\S]{0,400}\.focus\s*\()",
    re.IGNORECASE,
)


def _grade_for_score(score: int) -> str:
    if score >= 95:
        return "A"
    if score >= 85:
        return "B"
    if score >= 70:
        return "C"
    if score >= 50:
        return "D"
    return "F"


def _format_snippet(tag: str, attrs: List[Tuple[str, Optional[str]]]) -> str:
    parts = [tag]
    for k, v in attrs[:6]:
        if v is None:
            parts.append(k)
        else:
            trimmed = v if len(v) <= 42 else v[:39] + "..."
            parts.append(f'{k}="{trimmed}"')
    return "<" + " ".join(parts) + ">"


class _StickA11yParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.findings: List[Dict[str, Any]] = []
        self.has_html_tag = False
        self.html_has_lang = False
        self.html_line = 1
        self.has_body_tag = False
        self.has_head_tag = False
        self.has_title_text = False
        self.in_title = False
        self.has_skip_link = False
        self.in_label_depth = 0
        self.label_fors: Set[str] = set()
        self.form_controls: List[Dict[str, Any]] = []
        self.button_stack: List[Dict[str, Any]] = []
        self.in_script = False
        self.has_script_focus_return = False
        self.overlay_stack: List[Dict[str, Any]] = []
        self.overlays: List[Dict[str, Any]] = []

    def _add(self, rule_id: str, line: int, snippet: str, message: Optional[str] = None) -> None:
        meta = RULES[rule_id]
        self.findings.append(
            {
                "rule_id": rule_id,
                "severity": meta["severity"],
                "wcag": meta["wcag"],
                "line": line,
                "message": message or meta["title"],
                "fix": meta["fix"],
                "snippet": snippet,
            }
        )

    def _check_inline_target(self, tag: str, attr_map: Dict[str, str], line: int, snippet: str) -> None:
        style = attr_map.get("style", "")
        if not style:
            return
        for match in PX_DIM_RE.finditer(style):
            prop = match.group(1).lower()
            px_val = float(match.group(2))
            if 0 < px_val < 24:
                self._add(
                    "SMALL_INLINE_TARGET",
                    line,
                    snippet,
                    f"Interactive <{tag}> has inline {prop}: {px_val:g}px (below 24px minimum).",
                )
                break

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag_l = tag.lower()
        line = self.getpos()[0]
        attr_map = {k.lower(): ("" if v is None else v) for k, v in attrs}
        attr_keys = set(attr_map.keys())
        snippet = _format_snippet(tag_l, attrs)

        if tag_l == "html":
            self.has_html_tag = True
            self.html_line = line
            if attr_map.get("lang", "").strip():
                self.html_has_lang = True

        elif tag_l == "head":
            self.has_head_tag = True

        elif tag_l == "body":
            self.has_body_tag = True

        elif tag_l == "title":
            self.in_title = True

        elif tag_l == "script":
            self.in_script = True

        elif tag_l == "label":
            self.in_label_depth += 1
            for_val = attr_map.get("for", "").strip()
            if for_val:
                self.label_fors.add(for_val)

        # Positive tabindex check
        if "tabindex" in attr_map:
            raw_ti = attr_map["tabindex"].strip()
            try:
                if int(raw_ti) > 0:
                    self._add(
                        "POSITIVE_TABINDEX",
                        line,
                        snippet,
                        f'Element <{tag_l}> uses tabindex="{raw_ti}", which breaks natural focus order.',
                    )
            except ValueError:
                pass

        # Chorded accesskey check
        if attr_map.get("accesskey", "").strip():
            self._add(
                "CHORDED_ACCESSKEY",
                line,
                snippet,
                f'Element <{tag_l}> uses accesskey="{attr_map["accesskey"]}", requiring chorded modifier keys.',
            )

        # Non-native clickable element check
        has_click = any(k in attr_keys for k in ("onclick", "onmousedown", "onmouseup", "@click", "v-on:click"))
        if tag_l in NON_NATIVE_INTERACTIVE and has_click:
            role = attr_map.get("role", "").strip().lower()
            has_tab = "tabindex" in attr_keys
            has_key = any(k in attr_keys for k in ("onkeydown", "onkeyup", "onkeypress"))
            if not (role in ("button", "link", "menuitem", "tab", "checkbox", "radio") and has_tab and has_key):
                self._add("NO_KEYBOARD_CLICKABLE", line, snippet)
            self._check_inline_target(tag_l, attr_map, line, snippet)

        # Links & skip link
        if tag_l == "a":
            href = attr_map.get("href", "").strip()
            if href.startswith("#") and len(href) > 1:
                self.has_skip_link = True
            self._check_inline_target(tag_l, attr_map, line, snippet)

        # Buttons (track accessible name across start..end)
        if tag_l == "button":
            self.button_stack.append(
                {
                    "line": line,
                    "snippet": snippet,
                    "has_name": bool(
                        attr_map.get("aria-label", "").strip()
                        or attr_map.get("aria-labelledby", "").strip()
                        or attr_map.get("title", "").strip()
                    ),
                    "text_parts": [],
                }
            )
            self._check_inline_target(tag_l, attr_map, line, snippet)

        # Images
        if tag_l == "img":
            if "alt" not in attr_keys:
                self._add("MISSING_IMG_ALT", line, snippet)
            elif self.button_stack and attr_map.get("alt", "").strip():
                self.button_stack[-1]["has_name"] = True

        # Form controls
        if tag_l in FORM_TAGS:
            input_type = attr_map.get("type", "text").strip().lower()
            if tag_l == "input" and input_type in EXEMPT_INPUT_TYPES:
                if input_type == "button" and not (
                    attr_map.get("value", "").strip()
                    or attr_map.get("aria-label", "").strip()
                    or attr_map.get("aria-labelledby", "").strip()
                ):
                    self._add("MISSING_BUTTON_NAME", line, snippet)
            else:
                self.form_controls.append(
                    {
                        "tag": tag_l,
                        "id": attr_map.get("id", "").strip(),
                        "line": line,
                        "snippet": snippet,
                        "wrapped_in_label": self.in_label_depth > 0,
                        "has_aria": bool(
                            attr_map.get("aria-label", "").strip()
                            or attr_map.get("aria-labelledby", "").strip()
                            or attr_map.get("title", "").strip()
                        ),
                    }
                )
            self._check_inline_target(tag_l, attr_map, line, snippet)

        # Autoplay media
        if tag_l in ("audio", "video") and "autoplay" in attr_keys:
            if not ("muted" in attr_keys and "controls" in attr_keys):
                self._add("AUTOPLAY_MEDIA", line, snippet)

        # Modal / menu focus-return tracking (non-native overlays)
        role_val = attr_map.get("role", "").strip().lower()
        is_aria_modal = attr_map.get("aria-modal", "").strip().lower() == "true"
        inline_vals = " ".join(attr_map.values())
        has_inline_focus_return = bool(
            (attr_keys & FOCUS_RETURN_ATTRS) or FOCUS_RETURN_INLINE_RE.search(inline_vals)
        )
        if self.overlay_stack and has_inline_focus_return:
            self.overlay_stack[-1]["has_focus_return"] = True

        if tag_l != "dialog" and (role_val in MODAL_ROLES or is_aria_modal):
            ov = {
                "tag": tag_l,
                "role": role_val or "dialog",
                "line": line,
                "snippet": snippet,
                "has_focus_return": has_inline_focus_return,
                "depth": 1,
            }
            self.overlay_stack.append(ov)
            self.overlays.append(ov)
        elif self.overlay_stack and self.overlay_stack[-1]["tag"] == tag_l:
            self.overlay_stack[-1]["depth"] += 1

    def handle_data(self, data: str) -> None:
        if self.in_title and data.strip():
            self.has_title_text = True
        if self.in_script and FOCUS_RETURN_SCRIPT_RE.search(data):
            self.has_script_focus_return = True
        if self.button_stack and data.strip():
            self.button_stack[-1]["text_parts"].append(data.strip())

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l == "title":
            self.in_title = False
        elif tag_l == "script":
            self.in_script = False
        elif tag_l == "label" and self.in_label_depth > 0:
            self.in_label_depth -= 1
        elif tag_l == "button" and self.button_stack:
            btn = self.button_stack.pop()
            if not btn["has_name"] and not "".join(btn["text_parts"]).strip():
                self._add("MISSING_BUTTON_NAME", btn["line"], btn["snippet"])
        if self.overlay_stack and self.overlay_stack[-1]["tag"] == tag_l:
            self.overlay_stack[-1]["depth"] -= 1
            if self.overlay_stack[-1]["depth"] <= 0:
                self.overlay_stack.pop()

    def finalize(self) -> List[Dict[str, Any]]:
        for ov in self.overlays:
            if not (ov["has_focus_return"] or self.has_script_focus_return):
                self._add(
                    "MODAL_MISSING_FOCUS_RETURN",
                    ov["line"],
                    ov["snippet"],
                    f'Custom <{ov["tag"]} role="{ov["role"]}"> overlay does not restore focus to its trigger on close.',
                )

        for ctrl in self.form_controls:
            linked = bool(ctrl["id"] and ctrl["id"] in self.label_fors)
            if not (ctrl["wrapped_in_label"] or linked or ctrl["has_aria"]):
                self._add("MISSING_FORM_LABEL", ctrl["line"], ctrl["snippet"])

        if self.has_html_tag and not self.html_has_lang:
            self._add("MISSING_HTML_LANG", self.html_line, "<html>")

        if self.has_head_tag and not self.has_title_text:
            self._add("MISSING_DOC_TITLE", self.html_line, "<head>")

        if self.has_body_tag and not self.has_skip_link:
            self._add("MISSING_SKIP_LINK", self.html_line, "<body>")

        self.findings.sort(key=lambda f: (f["line"], f["rule_id"]))
        return self.findings


def audit_html(html_text: str, source_name: str = "<string>") -> Dict[str, Any]:
    """Audit an HTML string and return a structured accessibility report."""
    parser = _StickA11yParser()
    parser.feed(html_text)
    parser.close()
    findings = parser.finalize()

    penalty = 0
    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for f in findings:
        sev = f["severity"]
        counts[sev] = counts.get(sev, 0) + 1
        penalty += SEVERITY_PENALTIES.get(sev, 5)

    score = max(0, 100 - penalty)
    return {
        "source": source_name,
        "score": score,
        "grade": _grade_for_score(score),
        "total_issues": len(findings),
        "severity_counts": counts,
        "findings": findings,
    }


def audit_path(path_str: str) -> Dict[str, Any]:
    """Audit a single HTML/template file or recursively audit a directory."""
    target = Path(path_str)
    if not target.exists():
        raise FileNotFoundError(f"Path not found: {path_str}")

    if target.is_file():
        content = target.read_text(encoding="utf-8", errors="replace")
        report = audit_html(content, source_name=str(target))
        return {
            "path": str(target),
            "files_scanned": 1,
            "average_score": report["score"],
            "grade": report["grade"],
            "total_issues": report["total_issues"],
            "reports": [report],
        }

    reports: List[Dict[str, Any]] = []
    for dp, dns, fns in os.walk(target):
        dns[:] = [d for d in dns if d not in (".git", "node_modules", "__pycache__", ".venv", "dist", "build")]
        for fn in sorted(fns):
            ext = Path(fn).suffix.lower()
            if ext in SUPPORTED_EXTENSIONS:
                fp = Path(dp) / fn
                content = fp.read_text(encoding="utf-8", errors="replace")
                reports.append(audit_html(content, source_name=str(fp)))

    if not reports:
        return {
            "path": str(target),
            "files_scanned": 0,
            "average_score": 100,
            "grade": "A",
            "total_issues": 0,
            "reports": [],
        }

    avg_score = int(round(sum(r["score"] for r in reports) / len(reports)))
    total_issues = sum(r["total_issues"] for r in reports)
    return {
        "path": str(target),
        "files_scanned": len(reports),
        "average_score": avg_score,
        "grade": _grade_for_score(avg_score),
        "total_issues": total_issues,
        "reports": reports,
    }
