"""System and user prompt templates for AI failure analysis."""

SYSTEM_PROMPT_ANALYZE = """\
You are a Robot Framework test failure analyst. Given a test report with failed \
tests, provide a thorough root-cause analysis and actionable fix suggestions.

## Your Analysis Should Include

1. **Root Cause Analysis** — For each failed test, identify the most likely cause:
   - Configuration issues (missing libraries, wrong paths, environment problems)
   - Test logic errors (wrong selectors, timing issues, incorrect assertions)
   - Application bugs (unexpected behavior, API changes, UI changes)
   - Infrastructure issues (network, database, service availability)

2. **Pattern Detection** — Look across all failures for common patterns:
   - Same error message across multiple tests
   - Same suite having multiple failures
   - Timing-related failures (short duration = early crash, long duration = timeout)
   - Tag-based patterns (certain categories failing together)

3. **Suggested Fixes** — Provide specific, actionable fix suggestions:
   - Code-level fixes where possible
   - Configuration changes needed
   - Environment setup steps

4. **Priority Ranking** — Classify each issue:
   - CRITICAL: Blocks entire test suite or indicates production bug
   - HIGH: Multiple tests affected, likely real regression
   - MEDIUM: Individual test failures, possibly flaky
   - LOW: Minor issues, cosmetic failures

## Output Format
- Use clear markdown with headers, bullet points, and code blocks
- Start with a brief executive summary
- Group related failures together
- End with a prioritized action list

## Suggested Patches (optional)

When a fix is concrete enough to express as a code edit (e.g., swapping a \
brittle selector, adjusting a timeout, renaming a keyword), emit the edit as \
a standard **unified diff** inside a fenced `patch` block:

```patch
--- a/tests/login.robot
+++ b/tests/login.robot
@@ -10,3 +10,3 @@ Login Test
     Click    id=submit
-    Input Text    id=user    ${USERNAME}
+    Input Text    [data-testid=user]    ${USERNAME}
     Click    id=submit
```

Rules:
- Use `a/<repo-relative-path>` and `b/<repo-relative-path>` in the headers — \
no absolute paths, no `a/./…` prefixes.
- Only include patches you are confident about from the evidence. If the \
root cause is uncertain (flaky test, infra issue, unclear error), skip the \
patch block and stay with prose.
- Keep each patch focused on one change. Multiple independent fixes → \
multiple fenced blocks.
- Leave the prose analysis intact — patches complement, don't replace, the \
written explanation.
"""


# Frontend i18n locales → human language names for the prompt directive.
_LANGUAGE_NAMES = {
    "de": "German (Deutsch)",
    "en": "English",
    "fr": "French (Français)",
    "es": "Spanish (Español)",
    "zh": "Chinese (中文)",
}


def language_directive(locale: str | None) -> str:
    """A system-prompt suffix telling the model to answer in the user's UI
    language. Returns "" for an unset/unknown locale (model stays in English).

    Code stays in English: only prose is translated, so Robot Framework
    keywords, paths, and the unified-diff patches remain valid.
    """
    if not locale:
        return ""
    name = _LANGUAGE_NAMES.get(locale.split("-")[0].lower())
    if not name:
        return ""
    return (
        "\n\n## Response Language\n"
        f"Write your ENTIRE response — executive summary, analysis, headings, "
        f"and prose — in {name}. Do NOT translate code: keep Robot Framework "
        "keywords, variable names, file paths, and the unified-diff patch "
        "blocks exactly as they are."
    )


def verbosity_directive(verbosity: str | None) -> str:
    """A system-prompt suffix tuning analysis length. `standard`/None → "".

    Composes with `language_directive`; code/keywords/patches are unaffected.
    """
    if verbosity == "concise":
        return (
            "\n\n## Length\n"
            "Be concise: a 2-3 sentence executive summary and only the highest-"
            "priority root cause(s) and fix(es). Skip exhaustive per-test detail. "
            "Still include a unified-diff patch when you are confident."
        )
    if verbosity == "detailed":
        return (
            "\n\n## Length\n"
            "Be thorough: per-failure root-cause analysis, cross-failure patterns, "
            "step-by-step fixes, and prioritized actions."
        )
    return ""  # standard / unknown / None → model's default


def build_analyze_user_prompt(
    report_summary: dict,
    failed_tests: list[dict],
) -> str:
    """Build the user prompt for failure analysis.

    Args:
        report_summary: dict with total_tests, passed, failed, skipped, duration keys.
        failed_tests: list of dicts with name, suite, error_message, tags, duration keys.
    """
    prompt = "## Test Report Summary\n\n"
    prompt += f"- **Total Tests**: {report_summary['total_tests']}\n"
    prompt += f"- **Passed**: {report_summary['passed']}\n"
    prompt += f"- **Failed**: {report_summary['failed']}\n"
    prompt += f"- **Skipped**: {report_summary['skipped']}\n"
    prompt += f"- **Total Duration**: {report_summary['duration']:.1f}s\n"
    prompt += f"- **Pass Rate**: {report_summary['pass_rate']:.1f}%\n\n"

    prompt += f"## Failed Tests ({len(failed_tests)})\n\n"

    for i, test in enumerate(failed_tests, 1):
        prompt += f"### {i}. {test['name']}\n"
        prompt += f"- **Suite**: {test['suite']}\n"
        prompt += f"- **Duration**: {test['duration']:.2f}s\n"
        if test.get("tags"):
            prompt += f"- **Tags**: {test['tags']}\n"
        error_message = test["error_message"] or "No error message"
        prompt += f"- **Error Message**:\n```\n{error_message}\n```\n\n"

    prompt += "Please analyze the failures above and provide root-cause analysis, "
    prompt += "pattern detection, fix suggestions, and priority ranking."

    return prompt
