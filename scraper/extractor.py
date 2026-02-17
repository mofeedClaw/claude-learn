"""Content extraction from HTML — strips boilerplate, extracts documentation.

v2: Enhanced extraction with MDX/JSX support, structured data extraction,
    function signature parsing, and import statement detection.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import ClassVar


@dataclass
class CodeExample:
    """A structured code example extracted from documentation."""

    code: str
    language: str = ""
    imports: list[str] = field(default_factory=list)
    function_signatures: list[str] = field(default_factory=list)
    is_complete: bool = False  # has imports + main logic


@dataclass
class ExtractedContent:
    """Extracted content from a page."""

    title: str = ""
    text: str = ""
    code_blocks: list[str] = field(default_factory=list)
    headings: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    tables: list[str] = field(default_factory=list)
    word_count: int = 0
    # v2 additions
    structured_code: list[CodeExample] = field(default_factory=list)
    api_signatures: list[str] = field(default_factory=list)
    deprecation_notices: list[str] = field(default_factory=list)
    metadata: dict[str, str] = field(default_factory=dict)


class _TagStripper(HTMLParser):
    """Simple HTML to text converter that preserves structure."""

    # Tags that typically contain navigation/boilerplate
    SKIP_TAGS: ClassVar[set[str]] = {
        "nav",
        "header",
        "footer",
        "aside",
        "script",
        "style",
        "noscript",
        "svg",
        "iframe",
        "form",
        "template",  # v2: skip HTML templates (often framework boilerplate)
    }
    # Tags whose classes suggest navigation — expanded for modern doc sites
    SKIP_CLASSES: ClassVar[set[str]] = {
        "nav",
        "navbar",
        "sidebar",
        "footer",
        "header",
        "menu",
        "breadcrumb",
        "pagination",
        "cookie",
        "banner",
        "ad",
        "advertisement",
        # v2: additional patterns from modern doc frameworks (Docusaurus, Nextra, etc.)
        "theme-doc-sidebar",
        "table-of-contents",
        "toc",
        "edit-this-page",
        "docs-prevnext",
        "feedback",
        "newsletter",
        "social",
        "share",
        "related-posts",
        "announcement",
        "docusaurus-mt-lg",  # Docusaurus footer content
    }
    # v2: classes that indicate high-value content (boost these sections)
    CONTENT_CLASSES: ClassVar[set[str]] = {
        "markdown",
        "prose",
        "content",
        "article",
        "documentation",
        "api-content",
        "theme-doc-markdown",
        "mdx-content",
    }
    BLOCK_TAGS: ClassVar[set[str]] = {
        "p",
        "div",
        "section",
        "article",
        "main",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "li",
        "tr",
        "blockquote",
        "pre",
        "br",
        "hr",
    }

    def __init__(self) -> None:
        super().__init__()
        self.output: list[str] = []
        self.headings: list[str] = []
        self.code_blocks: list[str] = []
        self.structured_code: list[CodeExample] = []
        self.links: list[str] = []
        self._skip_depth = 0
        self._skip_stack: list[str] = []  # tracks which tags triggered skipping
        self._in_code = False
        self._code_buffer: list[str] = []
        self._code_lang = ""
        self._current_tag = ""
        self._heading_buffer: list[str] = []
        self._in_heading = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_dict = dict(attrs)
        classes = (attr_dict.get("class") or "").lower().split()
        # v2: also check data-* and role attributes for boilerplate detection
        role = (attr_dict.get("role") or "").lower()

        # Skip navigation/boilerplate elements (by tag name, CSS class, or ARIA role)
        is_boilerplate = (
            tag in self.SKIP_TAGS
            or any(c in self.SKIP_CLASSES for c in classes)
            or role in ("navigation", "banner", "contentinfo", "complementary")
        )
        if is_boilerplate:
            self._skip_depth += 1
            self._skip_stack.append(tag)
            return

        if self._skip_depth > 0:
            return

        self._current_tag = tag

        # Track code blocks — v2: capture language from class
        if tag in ("pre", "code"):
            self._in_code = True
            self._code_buffer = []
            # Detect language from class like "language-typescript" or "hljs language-js"
            for cls in classes:
                if cls.startswith("language-") or cls.startswith("lang-"):
                    self._code_lang = cls.split("-", 1)[1]
                    break

        # Track headings
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._in_heading = True
            self._heading_buffer = []

        # Extract links
        if tag == "a":
            href = attr_dict.get("href", "")
            if href and not href.startswith(("#", "javascript:", "mailto:")):
                self.links.append(href)

        # Add line breaks for block elements
        if tag in self.BLOCK_TAGS:
            self.output.append("\n")

    def handle_endtag(self, tag: str) -> None:
        # Check if this closing tag matches a skip-triggering open tag
        if self._skip_stack and tag == self._skip_stack[-1]:
            self._skip_stack.pop()
            self._skip_depth = max(0, self._skip_depth - 1)
            return

        if self._skip_depth > 0:
            return

        if tag in ("pre", "code") and self._in_code:
            self._in_code = False
            code = "".join(self._code_buffer).strip()
            if code and len(code) > 20:  # skip tiny inline code
                self.code_blocks.append(code)
                # v2: extract structured code info
                self.structured_code.append(_parse_code_example(code, self._code_lang))
            self._code_lang = ""

        if tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._in_heading:
            self._in_heading = False
            heading = "".join(self._heading_buffer).strip()
            if heading:
                self.headings.append(heading)

        if tag in self.BLOCK_TAGS:
            self.output.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return

        if self._in_code:
            self._code_buffer.append(data)

        if self._in_heading:
            self._heading_buffer.append(data)

        self.output.append(data)

    def get_text(self) -> str:
        text = "".join(self.output)
        # Collapse multiple newlines
        text = re.sub(r"\n{3,}", "\n\n", text)
        # Strip leading/trailing whitespace per line
        lines = [line.strip() for line in text.split("\n")]
        return "\n".join(lines).strip()


def _parse_code_example(code: str, language: str = "") -> CodeExample:
    """Parse a code block into structured components."""
    imports: list[str] = []
    signatures: list[str] = []

    # Detect imports (JS/TS, Python, Go, Rust)
    import_patterns = [
        re.compile(r"^(?:import|from)\s+.+", re.MULTILINE),  # JS/TS/Python
        re.compile(r'^const\s+\w+\s*=\s*require\(["\'].+["\']\)', re.MULTILINE),  # CJS
        re.compile(r"^use\s+\w+", re.MULTILINE),  # Rust
    ]
    for pat in import_patterns:
        imports.extend(pat.findall(code))

    # Detect function signatures
    sig_patterns = [
        re.compile(r"(?:export\s+)?(?:async\s+)?function\s+\w+\s*\([^)]*\)(?:\s*:\s*\w+)?"),  # JS/TS
        re.compile(r"(?:const|let)\s+\w+\s*=\s*(?:async\s+)?\([^)]*\)\s*(?::\s*\w+)?\s*=>"),  # Arrow
        re.compile(r"def\s+\w+\s*\([^)]*\)(?:\s*->\s*\w+)?"),  # Python
        re.compile(r"fn\s+\w+\s*(?:<[^>]+>)?\s*\([^)]*\)(?:\s*->\s*\w+)?"),  # Rust
        re.compile(r"func\s+\w+\s*\([^)]*\)(?:\s*\w+)?"),  # Go
    ]
    for pat in sig_patterns:
        signatures.extend(pat.findall(code))

    is_complete = bool(imports) and len(code.split("\n")) >= 3

    return CodeExample(
        code=code,
        language=language,
        imports=imports,
        function_signatures=signatures,
        is_complete=is_complete,
    )


def strip_mdx_jsx(text: str) -> str:
    """Strip MDX/JSX components from documentation text.

    Handles: import statements, JSX self-closing tags, JSX wrapper components,
    MDX component syntax like <Callout>, <Tab>, <Steps>, etc.
    """
    # Remove MDX import lines
    text = re.sub(r"^import\s+.*?$", "", text, flags=re.MULTILINE)
    # Remove JSX self-closing tags like <Component prop="val" />
    text = re.sub(r"<[A-Z]\w+(?:\s+[^>]*)?\s*/>", "", text)
    # Remove JSX wrapper open/close tags but keep content
    text = re.sub(r"</?[A-Z]\w+(?:\s+[^>]*)?>", "", text)
    # Remove {/* JSX comments */}
    text = re.sub(r"\{/\*.*?\*/\}", "", text, flags=re.DOTALL)
    # Remove export default/named exports wrapping content
    text = re.sub(r"^export\s+(?:default\s+)?(?:function|const)\s+\w+.*?{", "", text, flags=re.MULTILINE)
    return text


def _extract_deprecations(text: str) -> list[str]:
    """Extract deprecation notices from documentation text."""
    deprecations = []
    patterns = [
        re.compile(r"(?:deprecated|⚠️|warning)[:\s]+(.{20,200})", re.IGNORECASE),
        re.compile(r"(?:removed|breaking)[:\s]+(.{20,200})", re.IGNORECASE),
        re.compile(r"(?:do not use|avoid|legacy)[:\s]+(.{20,200})", re.IGNORECASE),
    ]
    for pat in patterns:
        for match in pat.finditer(text):
            notice = match.group(0).strip()
            if notice not in deprecations:
                deprecations.append(notice)
    return deprecations[:20]  # cap


def _extract_api_signatures(text: str) -> list[str]:
    """Extract API method/function signatures from documentation text."""
    signatures = []
    patterns = [
        # method(param, param) patterns in docs
        re.compile(r"`(\w+(?:\.\w+)*\([^)]*\))`"),
        # TypeScript-style signatures
        re.compile(r"`(\w+(?:<[^>]+>)?\([^)]*\)(?:\s*:\s*\w+(?:<[^>]+>)?)?)`"),
    ]
    for pat in patterns:
        for match in pat.finditer(text):
            sig = match.group(1)
            if sig not in signatures and len(sig) > 5:
                signatures.append(sig)
    return signatures[:50]


def extract_content(html: str, base_url: str = "") -> ExtractedContent:
    """Extract structured content from HTML.

    Strips navigation, headers, footers, ads, and other boilerplate.
    Preserves code blocks, headings, tables, and documentation text.
    """
    stripper = _TagStripper()
    try:
        stripper.feed(html)
    except Exception:
        # If HTML parsing fails, fall back to regex stripping
        text = re.sub(r"<[^>]+>", " ", html)
        text = re.sub(r"\s+", " ", text).strip()
        return ExtractedContent(text=text, word_count=len(text.split()))

    text = stripper.get_text()

    # v2: Strip MDX/JSX artifacts from text
    text = strip_mdx_jsx(text)

    # Resolve relative links
    if base_url:
        from urllib.parse import urljoin

        links = [urljoin(base_url, link) for link in stripper.links]
    else:
        links = stripper.links

    # Extract tables from HTML (simple regex approach)
    tables = _extract_tables(html)

    # v2: Extract structured data
    deprecations = _extract_deprecations(text)
    api_signatures = _extract_api_signatures(text)

    return ExtractedContent(
        title=stripper.headings[0] if stripper.headings else "",
        text=text,
        code_blocks=stripper.code_blocks,
        headings=stripper.headings,
        links=links,
        tables=tables,
        word_count=len(text.split()),
        structured_code=stripper.structured_code,
        api_signatures=api_signatures,
        deprecation_notices=deprecations,
    )


def _extract_tables(html: str) -> list[str]:
    """Extract markdown-like representations of HTML tables."""
    tables = []
    table_pattern = re.compile(r"<table[^>]*>(.*?)</table>", re.DOTALL | re.IGNORECASE)
    row_pattern = re.compile(r"<tr[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
    cell_pattern = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.DOTALL | re.IGNORECASE)

    for table_match in table_pattern.finditer(html):
        rows = []
        for row_match in row_pattern.finditer(table_match.group(1)):
            cells = []
            for cell_match in cell_pattern.finditer(row_match.group(1)):
                cell_text = re.sub(r"<[^>]+>", "", cell_match.group(1)).strip()
                cells.append(cell_text)
            if cells:
                rows.append(cells)

        if rows:
            # Convert to markdown table
            md_rows = []
            for i, row in enumerate(rows):
                md_rows.append("| " + " | ".join(row) + " |")
                if i == 0:
                    md_rows.append("| " + " | ".join("---" for _ in row) + " |")
            tables.append("\n".join(md_rows))

    return tables


def content_similarity(text1: str, text2: str) -> float:
    """Estimate similarity between two texts (0.0 to 1.0).

    Uses word-level Jaccard similarity for speed.
    """
    if not text1 or not text2:
        return 0.0

    words1 = set(text1.lower().split())
    words2 = set(text2.lower().split())

    if not words1 or not words2:
        return 0.0

    intersection = len(words1 & words2)
    union = len(words1 | words2)

    return intersection / union if union > 0 else 0.0
