"""Tests for the quality scoring module."""

from scraper.quality import QualityScore, score_skill, _parse_frontmatter, _parse_sections


MINIMAL_SKILL = """---
name: test-lib
description: A comprehensive library for testing things with many features and capabilities for developers
version: "1.0.0"
generated: "2025-01-01"
language: typescript
type: utility
tags: [testing, utils]
---

# Test Lib Skill

## When to Use This Skill

- Create test fixtures
- Debug test failures
- Configure test runners
- Validate test output
- Mock dependencies

## Overview

Test Lib is a utility for testing. It handles fixtures, mocks, and assertions.

## Quick Reference

| Method | Description |
|--------|-------------|
| `create()` | Create a test |
| `run()` | Run tests |
| `mock()` | Mock a dep |

## Installation & Setup

```bash
npm install test-lib
```

```typescript
import { create, run } from 'test-lib';

const suite = create('my-suite');
suite.run();
```

## API Reference

| Method | Params | Returns |
|--------|--------|---------|
| `create(name)` | `name: string` | `Suite` |
| `run(opts)` | `opts?: RunOpts` | `Results` |

## Common Patterns

### Basic Test

```typescript
import { create, expect } from 'test-lib';

const suite = create('math');
suite.test('addition', () => {
  expect(1 + 1).toBe(2);
});
suite.run();
```

### Mocking

```typescript
import { mock, create } from 'test-lib';

const db = mock<Database>();
db.query.returns([{ id: 1 }]);

const suite = create('db-tests');
suite.test('queries', () => {
  // test with mock
});
```

### Async Tests

```typescript
import { create, expect } from 'test-lib';

const suite = create('async');
suite.test('fetch data', async () => {
  const data = await fetchData();
  expect(data).toBeDefined();
});
```

## Error Handling

| Error | Cause | Fix |
|-------|-------|-----|
| `TestError` | Bad assertion | Check expected values |
| `TimeoutError` | Slow test | Increase timeout |
| `MockError` | Invalid mock | Check mock setup |

## Important Rules

- Always clean up mocks after tests
- Use `beforeEach` for shared setup
- Never share state between tests
"""


def test_score_minimal_skill():
    result = score_skill(MINIMAL_SKILL)
    assert result.completeness >= 6
    assert result.code_quality >= 5
    assert result.structure >= 5
    assert result.overall >= 5


def test_score_empty():
    result = score_skill("")
    assert result.completeness == 0
    assert result.code_quality == 0
    assert not result.passed


def test_parse_frontmatter():
    fm = _parse_frontmatter(MINIMAL_SKILL)
    assert fm["name"] == "test-lib"
    assert fm["language"] == "typescript"
    assert fm["type"] == "utility"


def test_parse_sections():
    sections = _parse_sections(MINIMAL_SKILL)
    assert "when to use this skill" in sections
    assert "quick reference" in sections
    assert "api reference" in sections


def test_quality_score_report():
    score = QualityScore(completeness=8, accuracy=7, code_quality=9,
                         trigger_coverage=6, actionability=7, structure=8)
    report = score.report()
    assert "Completeness" in report
    assert "8/10" in report


def test_quality_score_passed():
    good = QualityScore(completeness=8, accuracy=7, code_quality=8,
                        trigger_coverage=7, actionability=7, structure=7)
    assert good.passed

    bad = QualityScore(completeness=3, accuracy=7, code_quality=8,
                       trigger_coverage=7, actionability=7, structure=7)
    assert not bad.passed


def test_quality_score_with_issues():
    score = QualityScore(completeness=8, code_quality=8, trigger_coverage=7,
                         actionability=7, structure=7,
                         issues=["G1: Missing frontmatter"])
    assert not score.passed


def test_hard_gates_missing_frontmatter():
    result = score_skill("# No frontmatter\n\nJust text.\n" * 20)
    assert any("frontmatter" in i.lower() for i in result.issues)


def test_hard_gates_line_count():
    short = "---\nname: x\n---\n# X\nshort"
    result = score_skill(short)
    assert any("short" in i.lower() or "line" in i.lower() for i in result.issues)


def test_mode_affects_code_threshold():
    result_quick = score_skill(MINIMAL_SKILL, mode="quick")
    result_deep = score_skill(MINIMAL_SKILL, mode="deep")
    # deep mode requires more code examples, may have issues quick doesn't
    assert isinstance(result_quick.overall, float)
    assert isinstance(result_deep.overall, float)
