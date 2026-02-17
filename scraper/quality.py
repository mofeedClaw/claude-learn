"""Quality scoring for generated SKILL.md files.

Scores skill files on multiple dimensions to ensure high-quality output.
Used by the CLI for post-generation validation and by the /learn command
for its Phase 7 quality gate.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class QualityScore:
    """Quality assessment of a SKILL.md file."""

    completeness: int = 0  # 0-10: are all sections present?
    accuracy: int = 0  # 0-10: do params/types match? (needs reference data)
    code_quality: int = 0  # 0-10: runnable examples with imports?
    trigger_coverage: int = 0  # 0-10: will agents find this skill?
    actionability: int = 0  # 0-10: can an agent use this standalone?
    structure: int = 0  # 0-10: tables vs prose, organization

    issues: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)

    @property
    def overall(self) -> float:
        scores = [self.completeness, self.accuracy, self.code_quality,
                  self.trigger_coverage, self.actionability, self.structure]
        return round(sum(scores) / len(scores), 1)

    @property
    def passed(self) -> bool:
        """All dimensions >= 6 and no critical issues."""
        return all(s >= 6 for s in [
            self.completeness, self.code_quality,
            self.trigger_coverage, self.actionability, self.structure
        ]) and not self.issues

    def report(self) -> str:
        lines = [
            f"  Completeness:     {self.completeness}/10",
            f"  Accuracy:         {self.accuracy}/10",
            f"  Code Quality:     {self.code_quality}/10",
            f"  Trigger Coverage: {self.trigger_coverage}/10",
            f"  Actionability:    {self.actionability}/10",
            f"  Structure:        {self.structure}/10",
            f"  Overall:          {self.overall}/10",
        ]
        if self.issues:
            lines.append("\n  ❌ Issues:")
            for issue in self.issues:
                lines.append(f"    - {issue}")
        if self.warnings:
            lines.append("\n  ⚠️  Warnings:")
            for w in self.warnings:
                lines.append(f"    - {w}")
        if self.suggestions:
            lines.append("\n  💡 Suggestions:")
            for s in self.suggestions:
                lines.append(f"    - {s}")
        return "\n".join(lines)


# Required frontmatter fields
_REQUIRED_FRONTMATTER = {"name", "description", "version", "generated", "language", "type", "tags"}

# Required sections for a complete skill
_REQUIRED_SECTIONS = {
    "when to use this skill",
    "overview",
    "quick reference",
    "installation & setup",
    "api reference",
    "common patterns",
}

_OPTIONAL_SECTIONS = {
    "prerequisites",
    "core concepts",
    "error handling",
    "typescript integration",
    "testing",
    "deprecated / avoid",
    "migration notes",
    "important rules",
    "related skills",
}


def score_skill(content: str, mode: str = "default") -> QualityScore:
    """Score a SKILL.md file on all quality dimensions.

    Args:
        content: The full text of the SKILL.md file.
        mode: The depth mode ("quick", "default", "deep").

    Returns:
        QualityScore with scores and diagnostics.
    """
    score = QualityScore()
    lines = content.split("\n")
    line_count = len(lines)

    # --- Parse frontmatter ---
    frontmatter = _parse_frontmatter(content)
    sections = _parse_sections(content)
    code_blocks = _extract_code_blocks(content)
    tables = _extract_tables(content)

    # --- G1-G12: Hard quality gates ---
    _check_hard_gates(score, content, frontmatter, sections, code_blocks, tables, line_count, mode)

    # --- Completeness (0-10) ---
    score.completeness = _score_completeness(sections, frontmatter, mode)

    # --- Code Quality (0-10) ---
    score.code_quality = _score_code_quality(code_blocks)

    # --- Trigger Coverage (0-10) ---
    score.trigger_coverage = _score_trigger_coverage(frontmatter, sections)

    # --- Actionability (0-10) ---
    score.actionability = _score_actionability(sections, code_blocks, tables)

    # --- Structure (0-10) ---
    score.structure = _score_structure(sections, tables, line_count)

    # --- Accuracy (default 7 — needs reference data to score higher) ---
    score.accuracy = 7  # can't verify without reference; assume decent

    return score


def _parse_frontmatter(content: str) -> dict[str, str]:
    """Extract YAML frontmatter fields."""
    fm: dict[str, str] = {}
    match = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
    if not match:
        return fm
    for line in match.group(1).split("\n"):
        if ":" in line:
            key, _, val = line.partition(":")
            fm[key.strip()] = val.strip().strip('"').strip("'")
    return fm


def _parse_sections(content: str) -> dict[str, str]:
    """Parse markdown sections (## headings) into a dict."""
    sections: dict[str, str] = {}
    current_heading = ""
    current_lines: list[str] = []

    for line in content.split("\n"):
        heading_match = re.match(r"^##\s+(.+)$", line)
        if heading_match:
            if current_heading:
                sections[current_heading.lower()] = "\n".join(current_lines)
            current_heading = heading_match.group(1).strip()
            current_lines = []
        else:
            current_lines.append(line)

    if current_heading:
        sections[current_heading.lower()] = "\n".join(current_lines)

    return sections


def _extract_code_blocks(content: str) -> list[dict[str, str]]:
    """Extract fenced code blocks with language info."""
    blocks = []
    pattern = re.compile(r"```(\w*)\n(.*?)```", re.DOTALL)
    for match in pattern.finditer(content):
        blocks.append({"language": match.group(1), "code": match.group(2).strip()})
    return blocks


def _extract_tables(content: str) -> list[str]:
    """Find markdown tables in content."""
    tables = []
    table_pattern = re.compile(r"(\|.+\|\n\|[-| :]+\|\n(?:\|.+\|\n?)+)", re.MULTILINE)
    for match in table_pattern.finditer(content):
        tables.append(match.group(0))
    return tables


def _check_hard_gates(
    score: QualityScore,
    content: str,
    frontmatter: dict[str, str],
    sections: dict[str, str],
    code_blocks: list[dict[str, str]],
    tables: list[str],
    line_count: int,
    mode: str,
) -> None:
    """Check G1-G12 hard quality gates."""
    # G1: frontmatter fields
    missing_fm = _REQUIRED_FRONTMATTER - set(frontmatter.keys())
    if missing_fm:
        score.issues.append(f"G1: Missing frontmatter fields: {', '.join(sorted(missing_fm))}")

    # G2: description quality
    desc = frontmatter.get("description", "")
    if len(desc.split()) < 20:
        score.issues.append(f"G2: Description too short ({len(desc.split())} words, need 20+)")

    # G3: code blocks have language specifier
    bare_blocks = re.findall(r"```\n", content)
    if bare_blocks:
        score.issues.append(f"G3: {len(bare_blocks)} code block(s) missing language specifier")

    # G4: code examples include imports
    blocks_without_imports = 0
    for block in code_blocks:
        if block["language"] in ("typescript", "javascript", "ts", "js", "python", "py"):
            has_import = any(kw in block["code"] for kw in ["import ", "from ", "require(", "use "])
            if not has_import and len(block["code"].split("\n")) >= 5:
                blocks_without_imports += 1
    if blocks_without_imports > 0:
        score.warnings.append(f"G4: {blocks_without_imports} code block(s) may be missing imports")

    # G5: no `any` types in TS
    for block in code_blocks:
        if block["language"] in ("typescript", "ts"):
            any_count = len(re.findall(r"\bany\b", block["code"]))
            if any_count > 0:
                score.warnings.append(f"G5: Found {any_count} `any` type(s) in TypeScript examples")
                break

    # G7: minimum code examples
    min_examples = {"quick": 2, "default": 4, "deep": 8}.get(mode, 4)
    if len(code_blocks) < min_examples:
        score.issues.append(f"G7: Only {len(code_blocks)} code examples (need {min_examples}+ for {mode} mode)")

    # G8: no placeholder text
    placeholders = re.findall(r"\bTODO\b|\bTBD\b|\.\.\.(?!\.)", content)
    if placeholders:
        score.warnings.append(f"G8: Found {len(placeholders)} placeholder(s)")

    # G9: Quick Reference has a table
    qr = sections.get("quick reference", "")
    if qr and "|" not in qr:
        score.issues.append("G9: Quick Reference section has no table")

    # G10: Error Handling has a table
    eh = sections.get("error handling", "")
    if eh and "|" not in eh:
        score.warnings.append("G10: Error Handling section has no table")

    # G11: line count bounds
    if line_count < 80:
        score.issues.append(f"G11: File too short ({line_count} lines, need 80+)")
    elif line_count > 500:
        score.warnings.append(f"G11: File very long ({line_count} lines, consider trimming)")

    # G12: duplicate sections
    heading_counts: dict[str, int] = {}
    for line in content.split("\n"):
        m = re.match(r"^##\s+(.+)$", line)
        if m:
            h = m.group(1).strip().lower()
            heading_counts[h] = heading_counts.get(h, 0) + 1
    dups = {k: v for k, v in heading_counts.items() if v > 1}
    if dups:
        score.issues.append(f"G12: Duplicate sections: {', '.join(dups.keys())}")


def _score_completeness(sections: dict[str, str], frontmatter: dict[str, str], mode: str) -> int:
    """Score based on section presence and depth."""
    present = sum(1 for s in _REQUIRED_SECTIONS if s in sections)
    optional_present = sum(1 for s in _OPTIONAL_SECTIONS if s in sections)

    base = int((present / len(_REQUIRED_SECTIONS)) * 7)
    bonus = min(3, optional_present)

    # Penalize if frontmatter incomplete
    fm_complete = len(_REQUIRED_FRONTMATTER - set(frontmatter.keys())) == 0
    if not fm_complete:
        base = max(0, base - 2)

    return min(10, base + bonus)


def _score_code_quality(code_blocks: list[dict[str, str]]) -> int:
    """Score code examples on quality signals."""
    if not code_blocks:
        return 0

    total_score = 0
    for block in code_blocks:
        block_score = 0
        code = block["code"]

        # Has language specifier
        if block["language"]:
            block_score += 1

        # Has imports
        if any(kw in code for kw in ["import ", "from ", "require(", "use "]):
            block_score += 2

        # Has error handling
        if any(kw in code for kw in ["try", "catch", "except", "error", ".catch(", "Result<"]):
            block_score += 2

        # Is non-trivial (>3 lines)
        if len(code.split("\n")) >= 3:
            block_score += 1

        # Has comments
        if "//" in code or "#" in code or "/*" in code:
            block_score += 1

        # Not pseudocode
        if "// do something" not in code.lower() and "..." not in code:
            block_score += 1

        total_score += min(8, block_score)

    avg = total_score / len(code_blocks)
    return min(10, round(avg * 10 / 8))


def _score_trigger_coverage(frontmatter: dict[str, str], sections: dict[str, str]) -> int:
    """Score how well agents will find this skill."""
    score = 0
    desc = frontmatter.get("description", "")

    # Description length and specificity
    word_count = len(desc.split())
    if word_count >= 20:
        score += 3
    elif word_count >= 10:
        score += 1

    # Has action verbs
    action_verbs = {"create", "configure", "debug", "deploy", "build", "handle",
                    "manage", "integrate", "setup", "install", "test", "validate",
                    "parse", "fetch", "connect", "migrate", "authenticate"}
    desc_lower = desc.lower()
    verb_hits = sum(1 for v in action_verbs if v in desc_lower)
    score += min(3, verb_hits)

    # "When to Use" section has bullets
    wtu = sections.get("when to use this skill", "")
    bullet_count = wtu.count("- ")
    if bullet_count >= 5:
        score += 3
    elif bullet_count >= 3:
        score += 2
    elif bullet_count >= 1:
        score += 1

    # Tags present
    if frontmatter.get("tags"):
        score += 1

    return min(10, score)


def _score_actionability(
    sections: dict[str, str],
    code_blocks: list[dict[str, str]],
    tables: list[str],
) -> int:
    """Score: can an agent use this without external docs?"""
    score = 0

    # Has installation instructions
    setup = sections.get("installation & setup", "")
    if setup and any(kw in setup for kw in ["install", "npm", "pip", "cargo", "brew"]):
        score += 2

    # Has working code examples
    complete_examples = sum(1 for b in code_blocks
                           if any(kw in b["code"] for kw in ["import ", "from ", "require("]))
    if complete_examples >= 3:
        score += 3
    elif complete_examples >= 1:
        score += 1

    # Has API reference with param tables
    api = sections.get("api reference", "")
    if api and "|" in api:
        score += 2

    # Has error handling section
    if "error handling" in sections:
        score += 1

    # Has patterns section
    if "common patterns" in sections:
        score += 2

    return min(10, score)


def _score_structure(sections: dict[str, str], tables: list[str], line_count: int) -> int:
    """Score organization and scanability."""
    score = 0

    # Has tables (structured > prose)
    if len(tables) >= 3:
        score += 3
    elif len(tables) >= 1:
        score += 2

    # Good line count range
    if 100 <= line_count <= 400:
        score += 2
    elif 80 <= line_count <= 500:
        score += 1

    # Sections are well-organized (has subsections)
    subsection_count = sum(1 for s in sections.values() if "###" in s)
    if subsection_count >= 3:
        score += 2
    elif subsection_count >= 1:
        score += 1

    # Has headings hierarchy
    if len(sections) >= 5:
        score += 2
    elif len(sections) >= 3:
        score += 1

    # Quick Reference is prominent (near top)
    if "quick reference" in sections:
        score += 1

    return min(10, score)


def score_file(path: str | Path, mode: str = "default") -> QualityScore:
    """Score a SKILL.md file from disk."""
    content = Path(path).read_text(encoding="utf-8")
    return score_skill(content, mode)
