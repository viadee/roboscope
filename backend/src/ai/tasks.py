"""Background task for AI failure analysis."""

import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy import select

import src.auth.models  # noqa: F401 — FK resolution
import src.repos.models  # noqa: F401 — FK resolution
from src.ai.llm_client import call_llm
from src.ai.models import AiJob, AiProvider
from src.ai.prompts import (
    SYSTEM_PROMPT_ANALYZE,
    build_analyze_user_prompt,
    language_directive,
    verbosity_directive,
)
from src.database import get_sync_session
from src.reports.models import Report, TestResult

logger = logging.getLogger("roboscope.ai.tasks")


def _run_async(coro):
    """Run an async coroutine from a sync context (background thread)."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # We're in a thread with a running loop — create a new one
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(asyncio.run, coro).result()
        return loop.run_until_complete(coro)
    except RuntimeError:
        return asyncio.run(coro)


async def _gather_analysis_knowledge(failed_tests: list[dict]) -> list[dict]:
    """Gather keyword docs from rf-mcp for failed test error messages.

    Extracts keyword names mentioned in error messages and searches for their
    documentation to help the LLM provide better fix suggestions.
    """
    import re

    from src.ai import rf_knowledge

    if not rf_knowledge.is_available():
        return []

    keyword_docs: list[dict] = []
    try:
        # Extract keyword names from error messages
        search_terms: set[str] = set()
        for test in failed_tests:
            error = test.get("error_message") or ""
            # "No keyword with name 'Xyz' found."
            for match in re.findall(r"No keyword with name '([^']+)'", error):
                search_terms.add(match)
            # "Keyword 'Xyz' expected N arguments"
            for match in re.findall(r"Keyword '([^']+)'", error):
                search_terms.add(match)
            # Also search for the test name itself (might match a keyword)
            name = test.get("name", "")
            if name and len(name.split()) <= 5:
                search_terms.add(name)

        # Search rf-mcp for each term
        seen: set[str] = set()
        for term in list(search_terms)[:8]:
            if term in seen:
                continue
            seen.add(term)
            results = await rf_knowledge.search_keywords(term)
            for r in results[:2]:
                kw_name = r.get("name", "")
                if kw_name and kw_name not in seen:
                    seen.add(kw_name)
                    keyword_docs.append(
                        {
                            "name": kw_name,
                            "library": r.get("library", "?"),
                            "doc": r.get("doc", "No documentation"),
                        }
                    )
            if len(keyword_docs) >= 10:
                break

    except Exception:
        logger.debug("rf-mcp analysis enrichment failed", exc_info=True)

    return keyword_docs


def run_analyze(job_id: int, language: str | None = None, verbosity: str | None = None) -> None:
    """Background task: analyze test failures in a report.

    ``language`` is the frontend i18n locale (de/en/fr/es/zh); the analysis
    prose is produced in that language while code/patches stay verbatim.
    ``verbosity`` (concise|standard|detailed) tunes the analysis length.
    """
    with get_sync_session() as session:
        job = session.execute(select(AiJob).where(AiJob.id == job_id)).scalar_one_or_none()
        if not job:
            logger.error("Job %d not found", job_id)
            return

        job.status = "running"
        job.started_at = datetime.now(UTC)
        session.commit()

        try:
            provider = session.execute(
                select(AiProvider).where(AiProvider.id == job.provider_id)
            ).scalar_one()

            report = session.execute(select(Report).where(Report.id == job.report_id)).scalar_one()

            failed_results = list(
                session.execute(
                    select(TestResult)
                    .where(TestResult.report_id == report.id)
                    .where(TestResult.status == "FAIL")
                )
                .scalars()
                .all()
            )

            if not failed_results:
                job.result_preview = "No failed tests found in this report."
                job.token_usage = 0
                job.status = "completed"
                job.completed_at = datetime.now(UTC)
                session.commit()
                return

            total = report.total_tests
            passed = report.passed_tests
            report_summary = {
                "total_tests": total,
                "passed": passed,
                "failed": report.failed_tests,
                "skipped": report.skipped_tests,
                "duration": report.total_duration_seconds,
                "pass_rate": (passed / total * 100) if total > 0 else 0.0,
            }

            failed_tests = [
                {
                    "name": tr.test_name,
                    "suite": tr.suite_name,
                    "error_message": tr.error_message,
                    "tags": tr.tags,
                    "duration": tr.duration_seconds,
                }
                for tr in failed_results
            ]

            user_prompt = build_analyze_user_prompt(report_summary, failed_tests)

            # Enrich with rf-mcp keyword docs if available
            keyword_docs = _run_async(_gather_analysis_knowledge(failed_tests))
            if keyword_docs:
                docs_text = "\n".join(f"- **{kw['name']}**: {kw['doc']}" for kw in keyword_docs)
                user_prompt += (
                    "\n\n--- RF Keyword Documentation (via rf-mcp by Many Kasiriha) ---\n\n"
                    "Use this documentation to provide more accurate fix suggestions:\n\n"
                    + docs_text
                )

            system_prompt = (
                SYSTEM_PROMPT_ANALYZE
                + language_directive(language)
                + verbosity_directive(verbosity)
            )
            result = call_llm(provider, system_prompt, user_prompt)

            job.result_preview = result.content
            job.token_usage = result.tokens_used
            job.status = "completed"
            job.completed_at = datetime.now(UTC)
            session.commit()

            logger.info("Analyze job %d completed (%d tokens)", job_id, result.tokens_used)

        except Exception as e:
            logger.exception("Analyze job %d failed", job_id)
            job.status = "failed"
            job.error_message = str(e)
            job.completed_at = datetime.now(UTC)
            session.commit()
