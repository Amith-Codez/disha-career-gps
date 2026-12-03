from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import CSP_POLICY, PUBLIC_DIR, SECURITY_HEADERS
from app.main import create_app


class _AuditHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.html_lang: str | None = None
        self.skip_links: list[str] = []
        self.main_count = 0
        self.main_ids: list[str] = []
        self.h1_count = 0
        self.input_ids: list[str] = []
        self.label_fors: set[str] = set()
        self.aria_live_values: list[str] = []
        self.inline_style_tags = 0
        self.inline_style_attrs = 0
        self.inline_event_attrs: list[str] = []
        self.script_tags: list[dict[str, str | None]] = []
        self._in_script = False
        self._in_style = False
        self.inline_script_bodies: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        for key in attr_map:
            if key.lower().startswith("on"):
                self.inline_event_attrs.append(f"{tag}:{key}")
            if key.lower() == "style":
                self.inline_style_attrs += 1

        if tag == "html":
            self.html_lang = attr_map.get("lang")
        elif tag == "a" and (attr_map.get("href") or "").startswith("#"):
            if "skip" in (attr_map.get("class") or ""):
                self.skip_links.append(attr_map["href"] or "")
        elif tag == "main":
            self.main_count += 1
            if attr_map.get("id"):
                self.main_ids.append(attr_map["id"] or "")
        elif tag == "h1":
            self.h1_count += 1
        elif tag in {"input", "select", "textarea"}:
            self.input_ids.append(attr_map.get("id") or "")
        elif tag == "label" and attr_map.get("for"):
            self.label_fors.add(attr_map["for"] or "")
        elif tag == "script":
            self._in_script = True
            self.script_tags.append(attr_map)
        elif tag == "style":
            self._in_style = True
            self.inline_style_tags += 1

        if "aria-live" in attr_map and attr_map["aria-live"] is not None:
            self.aria_live_values.append(attr_map["aria-live"])

    def handle_data(self, data: str) -> None:
        if self._in_script and data.strip():
            self.inline_script_bodies.append(data.strip())

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._in_script = False
        elif tag == "style":
            self._in_style = False


def test_index_html_accessibility_and_csp_hygiene() -> None:
    html_text = (PUBLIC_DIR / "index.html").read_text(encoding="utf-8")
    parser = _AuditHTMLParser()
    parser.feed(html_text)
    parser.close()

    assert parser.html_lang == "en"
    assert "#main-content" in parser.skip_links
    assert parser.main_count == 1
    assert "main-content" in parser.main_ids
    assert parser.h1_count == 1
    assert parser.input_ids, "Expected form inputs in index.html"
    for input_id in parser.input_ids:
        assert input_id, "Every input must have a non-empty id"
        assert input_id in parser.label_fors, f"Missing <label for='{input_id}'>"

    assert "polite" in parser.aria_live_values
    assert parser.inline_style_tags == 0
    assert parser.inline_style_attrs == 0
    assert parser.inline_event_attrs == []
    assert parser.inline_script_bodies == []
    assert all(attrs.get("src") for attrs in parser.script_tags)


def test_frontend_bundle_size_and_safe_dom_apis() -> None:
    files = list(Path(PUBLIC_DIR).iterdir())
    total_bytes = sum(path.stat().st_size for path in files if path.is_file())
    assert total_bytes < 50_000, f"Frontend exceeds 50 KB budget ({total_bytes} bytes)"

    for js_file in Path(PUBLIC_DIR).glob("*.js"):
        source = js_file.read_text(encoding="utf-8")
        assert "innerHTML" not in source
        assert "outerHTML" not in source
        assert "eval(" not in source
        assert "document.write" not in source


def test_root_serves_index_html_with_csp_header() -> None:
    client = TestClient(create_app())
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    assert res.headers.get("Content-Security-Policy") == CSP_POLICY
    for key, value in SECURITY_HEADERS.items():
        assert res.headers.get(key) == value
    assert "From" in res.text
    assert "clear." in res.text
