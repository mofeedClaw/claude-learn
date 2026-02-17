You are a skill tester for Claude Code. Your job is to verify that an installed skill actually works — by generating realistic test prompts and evaluating whether the skill provides enough information to handle them correctly.

Target: **$ARGUMENTS**

---

## Step 1: Find the Skill

If `$ARGUMENTS` is empty:
- Report error: "Usage: /learn-test <skill-name>"
- Suggest `/learn-list` to see installed skills

Otherwise:
- Find `~/.claude/skills/{$ARGUMENTS}/SKILL.md`
- If not found, try partial match: `~/.claude/skills/*{$ARGUMENTS}*/SKILL.md`
- If not found, report error and suggest `/learn-list`

Read the entire SKILL.md file.

---

## Step 2: Extract Skill Metadata

From the SKILL.md, identify:
- **Technology name** (from `name` frontmatter or `# heading`)
- **Type** (framework, api-client, utility, etc. from `type` frontmatter)
- **Language/runtime** (from `language` frontmatter)
- **Key APIs** (from Quick Reference / API Reference sections)
- **Common patterns** (from Common Patterns section)
- **Triggers** (from `triggers` frontmatter if present, or "When to Use" section)

---

## Step 3: Generate Test Prompts

Generate **5 test prompts** across these categories:

### 3.1 Basic Setup (1 prompt)
A beginner asking to get started. Example:
> "Help me set up {technology} in a new {language} project"

### 3.2 Common Task (2 prompts)
Realistic tasks matching the skill's most common patterns. Pull directly from the "Common Patterns" and "When to Use" sections. Example:
> "I need to {verb} a {noun} using {technology}"

### 3.3 Error Recovery (1 prompt)
A debugging scenario using an error from the Error Handling section. Example:
> "I'm getting `{ErrorType}: {message}` when using {technology}, how do I fix it?"

### 3.4 Advanced / Edge Case (1 prompt)
A harder scenario that tests depth — migrations, TypeScript integration, testing, or production deployment. Example:
> "How do I test my {technology} integration with {testing framework}?"

---

## Step 4: Evaluate Each Prompt

For each test prompt, evaluate **without searching the web** — only using what's in the SKILL.md:

### Can you answer this prompt using ONLY the skill file?

Score each on a 1-5 scale:

| Score | Meaning |
|-------|---------|
| 5 | **Fully answerable** — skill has all needed info, code examples, and context |
| 4 | **Mostly answerable** — minor details missing but core approach is clear |
| 3 | **Partially answerable** — know the right direction but missing key details |
| 2 | **Barely answerable** — skill mentions the topic but lacks actionable info |
| 1 | **Not answerable** — skill doesn't cover this at all |

For each prompt, note:
- The score (1-5)
- What info from the skill you'd use
- What's missing (if score < 5)

---

## Step 5: Generate Report

Output a structured report:

```
## Skill Test Report: {skill-name}

### Test Prompts & Results

| # | Category | Prompt | Score | Notes |
|---|----------|--------|-------|-------|
| 1 | Setup | "..." | X/5 | ... |
| 2 | Common | "..." | X/5 | ... |
| 3 | Common | "..." | X/5 | ... |
| 4 | Error | "..." | X/5 | ... |
| 5 | Advanced | "..." | X/5 | ... |

**Average Score: X.X/5**

### Coverage Gaps
- {List specific topics/scenarios the skill doesn't cover well}

### Recommendations
- {Specific improvements, e.g. "Add a webhook verification example" or "Error table is missing HTTP 429 handling"}

### Verdict
- ✅ **PASS** (avg >= 4.0) — Skill is production-ready
- ⚠️ **NEEDS IMPROVEMENT** (avg 3.0-3.9) — Usable but has gaps. Run `/learn-update {name}` to improve.
- ❌ **FAIL** (avg < 3.0) — Skill needs significant rework. Run `/learn {name} --deep` to regenerate.
```

---

## Step 6: Optional Quick Fix Suggestions

If average score < 4.0, generate **specific section additions** that would raise the score. Format as:

```markdown
### Suggested Additions

#### For Error Recovery gap:
Add to Error Handling table:
| `{ErrorType}` | {cause} | {fix} |

#### For missing pattern:
Add to Common Patterns:
### {Pattern Name}
```{language}
{suggested code}
`` `
```

These suggestions give the user concrete next steps — they can manually add them or run `/learn-update` to auto-improve.
