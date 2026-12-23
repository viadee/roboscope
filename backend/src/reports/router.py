"""Report API endpoints."""

import csv
import io
import json
import logging
import mimetypes
import shutil
import zipfile
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.auth.constants import Role
from src.auth.dependencies import (
    get_current_user,
    require_effective_role_for_report,
    require_role,
)
from src.auth.models import User
from src.auth.service import decode_token, get_user_by_id
from src.config import settings
from src.database import get_db
from src.execution.masking import Masker, mask_bytes, mask_json, run_masker
from src.rate_limit import limiter
from src.reports.models import Report, TestResult
from src.reports.parser import parse_output_xml, parse_output_xml_deep
from src.reports.schemas import (
    MissingLibrariesResponse,
    ReportCompareResponse,
    ReportDetailResponse,
    ReportResponse,
    TestHistoryResponse,
    TestResultResponse,
    UniqueTestResponse,
    XmlReportDataResponse,
)
from src.reports.service import (
    compare_reports,
    delete_report,
    detect_missing_libraries,
    get_report,
    get_test_history,
    get_test_results,
    list_reports,
    list_unique_tests,
    render_xunit,
)

optional_bearer = HTTPBearer(auto_error=False)

logger = logging.getLogger("roboscope.reports")

router = APIRouter()


def _authenticate_flexible(
    token: str | None,
    credentials: HTTPAuthorizationCredentials | None,
    db: Session,
) -> tuple[User, str]:
    """Authenticate via query param token or Bearer header.

    Returns the authenticated user *and* the raw JWT string — callers
    that need to embed the token into served HTML (e.g. as an iframe
    base href) can lift it from here without re-checking the request.
    Raises 401 if neither auth scheme works.
    """
    # Try query param token first (for iframe/download URLs)
    raw_token = token
    if not raw_token and credentials:
        raw_token = credentials.credentials

    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    try:
        payload = decode_token(raw_token)
        if payload.get("type") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type",
            )
        user_id = int(payload["sub"])
        user = get_user_by_id(db, user_id)
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or inactive user",
            )
        return user, raw_token
    except (ValueError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        ) from None


def _masker(db: Session, report: Report) -> Masker:
    """#107: masks the secret values of the report's run's environment on the way out
    (a report stored before masking, or before a variable was marked secret)."""
    from src.execution.models import ExecutionRun

    run = db.get(ExecutionRun, report.execution_run_id) if report.execution_run_id else None
    return run_masker(db, run.environment_id if run else None)


@router.get("", response_model=list[ReportResponse])
def get_reports(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    repository_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """List reports with pagination."""
    reports, total = list_reports(db, page, page_size, repository_id)
    return [ReportResponse.model_validate(r) for r in reports]


@router.delete("/all", status_code=status.HTTP_200_OK)
def delete_all_reports(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_role(Role.ADMIN)),
):
    """Delete all reports, test results, and associated files on disk."""
    reports = list(db.execute(select(Report)).scalars().all())
    deleted_dirs = sum(delete_report(db, report) for report in reports)
    logger.info("Deleted %d reports and %d output directories", len(reports), deleted_dirs)
    return {"deleted": len(reports), "dirs_cleaned": deleted_dirs}


@router.post("/upload", response_model=ReportDetailResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
def upload_archive(
    request: Request,
    file: UploadFile,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_role(Role.RUNNER)),  # the floor of starting a run
):
    """Upload a Robot Framework report ZIP for offline analysis.

    The ZIP must contain an output.xml file. Optionally includes report.html
    and log.html for HTML report viewing.
    """
    if not file.filename or not file.filename.lower().endswith(".zip"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be a .zip archive",
        )

    # Story ROBUSTNESS-1 — streaming upload-size guard. The previous
    # implementation called `file.file.read()` *first* and only then
    # checked `len(content) > MAX_UPLOAD_BYTES`. A hostile 10 GB POST
    # therefore allocated 10 GB of process RAM before the 413 fired.
    # Now: (a) reject up-front via Content-Length when the header is
    # present and oversized, (b) read in 1 MiB chunks and abort the
    # moment we cross the cap.
    MAX_UPLOAD_BYTES = 500 * 1024 * 1024  # 500 MB
    CHUNK_SIZE = 1024 * 1024  # 1 MiB

    declared_length = request.headers.get("content-length")
    if declared_length is not None:
        try:
            if int(declared_length) > MAX_UPLOAD_BYTES:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=(
                        f"Declared Content-Length ({declared_length} bytes) "
                        f"exceeds maximum {MAX_UPLOAD_BYTES} bytes."
                    ),
                )
        except ValueError:
            # Malformed header — let the streaming guard catch it.
            pass

    try:
        buffer = io.BytesIO()
        total = 0
        while True:
            chunk = file.file.read(CHUNK_SIZE)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_UPLOAD_BYTES:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=(
                        f"Upload exceeded maximum {MAX_UPLOAD_BYTES} bytes "
                        f"after {total} bytes received."
                    ),
                )
            buffer.write(chunk)
        content = buffer.getvalue()

        if not zipfile.is_zipfile(io.BytesIO(content)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is not a valid ZIP archive",
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error reading uploaded file: {e}",
        ) from e

    # Extract to a unique directory under REPORTS_DIR/archives/
    import uuid

    archive_id = uuid.uuid4().hex[:12]
    archive_name = Path(file.filename).stem
    extract_dir = Path(settings.REPORTS_DIR) / "archives" / f"{archive_name}_{archive_id}"
    extract_dir.mkdir(parents=True, exist_ok=True)

    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            # Zip Slip protection: reject entries that escape the target directory
            resolved_base = extract_dir.resolve()
            for member in zf.namelist():
                member_path = (extract_dir / member).resolve()
                if not member_path.is_relative_to(resolved_base):
                    shutil.rmtree(extract_dir, ignore_errors=True)
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Zip entry attempts path traversal: {member}",
                    )
            zf.extractall(extract_dir)
    except HTTPException:
        raise
    except Exception as e:
        shutil.rmtree(extract_dir, ignore_errors=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error extracting ZIP: {e}",
        ) from e

    # Find output.xml (may be at root or one level deep)
    output_xml = None
    report_html = None
    log_html = None

    for xml_path in extract_dir.rglob("output.xml"):
        output_xml = xml_path
        break

    if output_xml is None:
        shutil.rmtree(extract_dir, ignore_errors=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No output.xml found in the uploaded archive",
        )

    # Look for report.html and log.html near output.xml
    xml_dir = output_xml.parent
    for html_candidate in xml_dir.glob("report.html"):
        report_html = html_candidate
    for html_candidate in xml_dir.glob("log.html"):
        log_html = html_candidate

    # Parse output.xml
    try:
        parsed = parse_output_xml(str(output_xml))
    except Exception as e:
        shutil.rmtree(extract_dir, ignore_errors=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error parsing output.xml: {e}",
        ) from e

    # Create Report record (no execution_run_id for archives)
    report = Report(
        execution_run_id=None,
        archive_name=archive_name,
        output_xml_path=str(output_xml),
        log_html_path=str(log_html) if log_html else None,
        report_html_path=str(report_html) if report_html else None,
        total_tests=parsed.total_tests,
        passed_tests=parsed.passed_tests,
        failed_tests=parsed.failed_tests,
        skipped_tests=parsed.skipped_tests,
        total_duration_seconds=parsed.total_duration_seconds,
    )
    db.add(report)
    db.flush()
    db.refresh(report)

    # Create TestResult records
    for tr in parsed.test_results:
        test_result = TestResult(
            report_id=report.id,
            suite_name=tr.suite_name,
            test_name=tr.test_name,
            status=tr.status,
            duration_seconds=tr.duration_seconds,
            error_message=tr.error_message or None,
            tags=",".join(tr.tags) if tr.tags else None,
            start_time=tr.start_time or None,
            end_time=tr.end_time or None,
        )
        db.add(test_result)
    db.flush()

    logger.info(
        "Archive uploaded: %s — %d tests (%d passed, %d failed)",
        archive_name,
        parsed.total_tests,
        parsed.passed_tests,
        parsed.failed_tests,
    )

    results = get_test_results(db, report.id)
    return ReportDetailResponse(
        report=ReportResponse.model_validate(report),
        test_results=[TestResultResponse.model_validate(r) for r in results],
    )


@router.get("/compare", response_model=ReportCompareResponse)
def compare(
    report_a: int = Query(..., description="First report ID"),
    report_b: int = Query(..., description="Second report ID"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Compare two reports."""
    try:
        return compare_reports(db, report_a, report_b)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e


@router.get("/tests/unique", response_model=list[UniqueTestResponse])
def get_unique_tests(
    search: str | None = Query(default=None, description="Filter by test name"),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """List unique test names with latest status and run count."""
    return list_unique_tests(db, search=search, limit=limit)


@router.get("/tests/history", response_model=TestHistoryResponse)
def get_test_history_endpoint(
    test_name: str = Query(..., description="Exact test name"),
    suite_name: str | None = Query(default=None, description="Filter by suite name"),
    days: int = Query(default=90, ge=1, le=365),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Get pass/fail history for a specific test over time."""
    return get_test_history(db, test_name=test_name, suite_name=suite_name, days=days)


@router.get("/{report_id}/missing-libraries", response_model=MissingLibrariesResponse)
def get_missing_libraries(
    report_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Detect missing libraries from failed test error messages."""
    report = get_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return detect_missing_libraries(db, report_id)


@router.get("/{report_id}", response_model=ReportDetailResponse)
def get_report_detail(
    report_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Get report with all test results."""
    report = get_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    results = get_test_results(db, report_id)

    # Diagnostic detection — pattern-match on the run + test result
    # error messages and surface an actionable banner code if any
    # well-known failure mode is recognised (e.g. missing Playwright
    # browser binaries → suggest `rfbrowser init`). Returns None
    # silently when nothing matches; banner stays hidden.
    from src.execution.diagnostics import detect_report_diagnostic
    from src.execution.models import ExecutionRun

    diagnostic: dict | None = None
    run = None
    if report.execution_run_id is not None:
        run = db.execute(
            select(ExecutionRun).where(ExecutionRun.id == report.execution_run_id)
        ).scalar_one_or_none()
        diagnostic = detect_report_diagnostic(run, results)

    detail = ReportDetailResponse(
        report=ReportResponse.model_validate(report),
        test_results=[TestResultResponse.model_validate(r) for r in results],
        diagnostic=diagnostic,
        repository_id=run.repository_id if run else None,
    )
    return mask_json(detail.model_dump(mode="json"), _masker(db, report))


@router.get("/{report_id}/html")
def get_report_html(
    report_id: int,
    token: str | None = Query(default=None),
    credentials: HTTPAuthorizationCredentials | None = Depends(optional_bearer),
    db: Session = Depends(get_db),
):
    """Resolve the report's HTML URL.

    The endpoint authenticates the caller (JWT via Authorization header
    OR `?token=<jwt>` query) and 302-redirects to the asset URL
    `/reports/{id}/assets/report.html?at=<asset_token>` so the browser
    follows up directly. The asset token is short-lived (1 h) and
    report-scoped (Story SECURITY-3).

    Why a redirect instead of streaming the HTML inline with a
    `<base href>` injection (the previous implementation): when the
    iframe is loaded from a Blob URL (or any URL that the report's
    own JS doesn't see as `log.html`'s sibling), Robot Framework's
    in-page click handlers do `window.location.href = "log.html#xxx"`
    which resolves against the IFRAME'S URL — the `<base href>` only
    affects HTML link resolution, not JS-driven navigation. Result:
    clicking a test row navigated the iframe to a 404.

    Serving the report from the asset URL means subsequent
    `location.href = "log.html"` calls resolve to
    `/reports/{id}/assets/log.html`, which IS the right file.
    """
    _user, _raw_token = _authenticate_flexible(token, credentials, db)

    report = get_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    if not report.report_html_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="HTML report not available",
        )

    html_path = Path(report.report_html_path)
    if not html_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="HTML report file not found on disk",
        )

    from fastapi.responses import RedirectResponse

    from src.reports.asset_tokens import mint_asset_token

    asset_token = mint_asset_token(report_id)
    return RedirectResponse(
        url=f"/api/v1/reports/{report_id}/assets/report.html?at={asset_token}",
        status_code=status.HTTP_302_FOUND,
    )


@router.get("/{report_id}/assets/{file_path:path}")
def get_report_asset(
    report_id: int,
    file_path: str,
    token: str | None = Query(default=None),
    at: str | None = Query(default=None),
    credentials: HTTPAuthorizationCredentials | None = Depends(optional_bearer),
    db: Session = Depends(get_db),
):
    """Serve a file from the report's output directory (screenshots, etc.).

    Story REPORT-1: requires authentication.
    Story SECURITY-3: accepts a purpose-built signed asset token
    (`?at=…`) in addition to the legacy `Bearer` header / `?token=<jwt>`
    JWT path. The asset token is short-lived (1 h) and scoped to
    a single report so iframe URLs leaking out have a tiny blast
    radius. Path-traversal guard remains layered on top of auth.
    """
    # Asset-token path: try first, since it's the cheapest check (no DB
    # roundtrip, no user lookup) and is what iframe-loaded HTML uses.
    from src.reports.asset_tokens import verify_asset_token

    if at and verify_asset_token(at, report_id):
        pass  # authenticated
    else:
        # Fall back to JWT or Bearer auth.
        _authenticate_flexible(token, credentials, db)
    report = get_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    if not report.output_xml_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report output directory not available",
        )

    output_dir = Path(report.output_xml_path).parent.resolve()
    requested_path = (output_dir / file_path).resolve()

    # Security: prevent path traversal
    try:
        requested_path.relative_to(output_dir)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: path traversal detected",
        ) from None

    if not requested_path.exists() or not requested_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"File not found: {file_path}",
        )

    media_type = mimetypes.guess_type(str(requested_path))[0] or "application/octet-stream"

    # When serving an HTML file (report.html / log.html), inject a
    # `<base href>` carrying a freshly-minted asset token so every
    # relative link / asset URL inside the document inherits the
    # auth context. Without this, Robot Framework's in-page JS
    # constructs `location.href = "log.html#xxx"` and the browser
    # navigates to `/api/v1/reports/X/assets/log.html` WITHOUT the
    # `?at=…` query (RFC 3986 query-inheritance is observably
    # unreliable when the source URL was built by JS rather than
    # parsed from HTML), so the asset endpoint rejects it as
    # unauthenticated. The injected `<base>` makes resolution
    # deterministic for HTML-defined AND JS-driven navigation. */
    if media_type == "text/html" or str(requested_path).lower().endswith((".html", ".htm")):
        from src.reports.asset_tokens import mint_asset_token

        try:
            html_content = requested_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"File not found: {file_path}") from None
        html_content = _masker(db, report)(html_content)
        fresh_token = mint_asset_token(report_id)
        base_tag = f'<base href="/api/v1/reports/{report_id}/assets/?at={fresh_token}">'
        # Robot's report.html uses fragment-only links like
        # `<a href="#totals">`. With our base href those resolve to
        # `<base>/?at=…#totals` — the asset endpoint receives an empty
        # file_path and 404s ("File not found"). Intercept clicks on
        # fragment-only anchors and just update window.location.hash
        # so the browser scrolls without re-fetching the directory.
        fragment_fix_script = (
            "<script>"
            "document.addEventListener('click',function(e){"
            "var a=e.target&&e.target.closest&&e.target.closest('a[href^=\"#\"]');"
            "if(a){"
            "var hash=a.getAttribute('href');"
            "if(hash&&hash!=='#'){"
            "e.preventDefault();"
            "if(typeof a.onclick==='function')a.onclick(e);"
            "window.location.hash=hash.substring(1);"
            "}"
            "}"
            "});"
            "</script>"
        )
        injected = base_tag + fragment_fix_script
        if "<head>" in html_content:
            html_content = html_content.replace("<head>", f"<head>{injected}", 1)
        elif "<HEAD>" in html_content:
            html_content = html_content.replace("<HEAD>", f"<HEAD>{injected}", 1)
        else:
            html_content = injected + html_content
        return Response(content=html_content, media_type="text/html")

    if media_type.startswith(("image/", "video/")):
        return FileResponse(str(requested_path), media_type=media_type)
    return Response(
        content=mask_bytes(requested_path.read_bytes(), _masker(db, report)), media_type=media_type
    )


@router.get("/{report_id}/zip")
def get_report_zip(
    report_id: int,
    token: str | None = Query(default=None),
    credentials: HTTPAuthorizationCredentials | None = Depends(optional_bearer),
    db: Session = Depends(get_db),
):
    """Download the entire report directory as a ZIP archive."""
    _authenticate_flexible(token, credentials, db)
    report = get_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    if not report.output_xml_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report output directory not available",
        )

    output_dir = Path(report.output_xml_path).parent
    if not output_dir.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report output directory not found on disk",
        )

    # Create in-memory ZIP
    mask = _masker(db, report)
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in output_dir.rglob("*"):
            if file_path.is_file():
                arcname = file_path.relative_to(output_dir).as_posix()
                zf.writestr(arcname, mask_bytes(file_path.read_bytes(), mask))

    zip_buffer.seek(0)
    zip_filename = f"report_{report_id}.zip"

    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{zip_filename}"'},
    )


@router.get("/{report_id}/xml-data", response_model=XmlReportDataResponse)
def get_report_xml_data(
    report_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Get deep-parsed XML data with full keyword-level hierarchy."""
    report = get_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    if not report.output_xml_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report output XML not available",
        )

    xml_path = Path(report.output_xml_path)
    if not xml_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="output.xml not found on disk",
        )

    try:
        data = parse_output_xml_deep(str(xml_path))
    except Exception as e:
        logger.error("Failed to parse output.xml for report %d: %s", report_id, e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to parse output.xml: {e}",
        ) from e

    return mask_json(data, _masker(db, report))


@router.get("/{report_id}/tests", response_model=list[TestResultResponse])
def get_report_tests(
    report_id: int,
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Get individual test results for a report."""
    report = get_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    results = get_test_results(db, report_id)
    if status_filter:
        results = [r for r in results if r.status == status_filter.upper()]

    mask = _masker(db, report)
    return [
        mask_json(TestResultResponse.model_validate(r).model_dump(mode="json"), mask)
        for r in results
    ]


_EXPORT_COLUMNS = (
    "suite_name",
    "test_name",
    "long_name",
    "status",
    "duration_seconds",
    "tags",
    "start_time",
    "end_time",
    "error_message",
)


def _csv_safe(value: object) -> object:
    """Neutralise spreadsheet formula injection (OWASP CSV injection)."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


@router.get("/{report_id}/export")
def export_report_results(
    report_id: int,
    format: Literal["csv", "json", "junit"] = Query(...),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Download a report's test results as CSV, JSON or JUnit/xUnit XML."""
    report = get_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    if format == "junit":
        try:
            body = render_xunit(report.output_xml_path)
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail="output.xml not found") from None
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return Response(
            content=mask_bytes(body, _masker(db, report)),
            media_type="application/xml",
            headers={"Content-Disposition": f'attachment; filename="report_{report_id}_xunit.xml"'},
        )

    rows = mask_json(
        [
            TestResultResponse.model_validate(r).model_dump(mode="json")
            for r in get_test_results(db, report_id)
        ],
        _masker(db, report),
    )
    filename = f"report_{report_id}_results.{format}"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}

    if format == "json":
        return Response(
            content=json.dumps(rows, ensure_ascii=False, indent=2),
            media_type="application/json",
            headers=headers,
        )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(_EXPORT_COLUMNS)
    for row in rows:
        writer.writerow([_csv_safe(row[c]) for c in _EXPORT_COLUMNS])
    return Response(content=buf.getvalue(), media_type="text/csv; charset=utf-8", headers=headers)


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_single_report(
    report_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_effective_role_for_report(Role.EDITOR)),
):
    """Delete one report (EDITOR on the report's repo; global EDITOR for uploads)."""
    report = get_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    delete_report(db, report)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
