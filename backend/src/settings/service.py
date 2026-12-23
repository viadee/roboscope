"""Application settings service."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.settings.models import AppSetting
from src.settings.schemas import SettingUpdate

# Default settings to seed on first start
DEFAULT_SETTINGS = [
    {
        "key": "default_runner",
        "value": "subprocess",
        "value_type": "string",
        "category": "execution",
        "description": "Default runner type (subprocess or docker)",
    },
    {
        "key": "default_timeout",
        "value": "3600",
        "value_type": "int",
        "category": "execution",
        "description": "Default timeout in seconds",
    },
    {
        "key": "git_sync_interval",
        "value": "15",
        "value_type": "int",
        "category": "git",
        "description": "Git auto-sync interval in minutes",
    },
    {
        "key": "report_retention_days",
        "value": "90",
        "value_type": "int",
        "category": "retention",
        "description": "Days to keep reports",
    },
    {
        "key": "log_retention_days",
        "value": "30",
        "value_type": "int",
        "category": "retention",
        "description": "Days to keep logs",
    },
    {
        "key": "log_level",
        "value": "INFO",
        "value_type": "string",
        "category": "general",
        "description": "Application log level",
    },
    {
        "key": "enable_notifications",
        "value": "true",
        "value_type": "bool",
        "category": "general",
        "description": "Enable WebSocket notifications",
    },
    {
        "key": "docker_default_image",
        "value": "python:3.12-slim",
        "value_type": "string",
        "category": "docker",
        "description": "Default Docker image for test execution",
    },
    {
        "key": "docker_memory_limit",
        "value": "2g",
        "value_type": "string",
        "category": "docker",
        "description": "Docker container memory limit",
    },
    {
        "key": "rf_mcp_auto_start",
        "value": "false",
        "value_type": "bool",
        "category": "ai",
        "description": "Auto-start rf-mcp server on app startup",
    },
    {
        "key": "rf_mcp_environment_id",
        "value": "",
        "value_type": "string",
        "category": "ai",
        "description": "Environment ID for rf-mcp server",
    },
    {
        "key": "rf_mcp_port",
        "value": "9090",
        "value_type": "int",
        "category": "ai",
        "description": "Port for rf-mcp server",
    },
    {
        "key": "sso_emergency_bypass",
        "value": "false",
        "value_type": "bool",
        "category": "auth",
        "description": "Enable local-login fallback during SSO outage.",
    },
    {
        "key": "sso_emergency_bypass_expires_at",
        "value": "",
        "value_type": "string",
        "category": "auth",
        "description": "ISO-8601 auto-expiry for emergency bypass (empty = inactive).",
    },
    {
        "key": "deprovision_retention_days",
        "value": "90",
        "value_type": "int",
        "category": "auth",
        "description": "Days before deprovisioned-user cleanup.",
    },
    {
        "key": "admin_contact_email",
        "value": "admin@roboscope.local",
        "value_type": "string",
        "category": "auth",
        "description": "Displayed on SSO outage screen as admin contact.",
    },
    {
        "key": "hide_local_login_form",
        "value": "false",
        "value_type": "bool",
        "category": "auth",
        "description": "Hide the email/password login form when SSO is the only permitted login path.",
    },
    # Epic GOV — deployment governance feature flags (category "features").
    # Default ON = today's behavior. An ENV override (ROBOSCOPE_FEATURE_<KEY>)
    # wins over this DB value and locks the toggle in the UI.
    {
        "key": "features.packageManagement",
        "value": "true",
        "value_type": "bool",
        "category": "features",
        "description": "Allow users to install/uninstall/upgrade packages, build Docker images, and run rfbrowser init. Turn off on managed/remote installs where environments are administered centrally.",
    },
    # GOV-4 — minimum role per package operation (only consulted when
    # packageManagement is ON). Default "editor" preserves pre-GOV behavior.
    {
        "key": "features.packageManagement.role.install",
        "value": "editor",
        "value_type": "string",
        "category": "features",
        "description": "Minimum role to install packages / set up the default environment.",
    },
    {
        "key": "features.packageManagement.role.uninstall",
        "value": "editor",
        "value_type": "string",
        "category": "features",
        "description": "Minimum role to uninstall packages.",
    },
    {
        "key": "features.packageManagement.role.upgrade",
        "value": "editor",
        "value_type": "string",
        "category": "features",
        "description": "Minimum role to upgrade packages.",
    },
    {
        "key": "features.packageManagement.role.docker_build",
        "value": "editor",
        "value_type": "string",
        "category": "features",
        "description": "Minimum role to build Docker images.",
    },
    {
        "key": "features.packageManagement.role.rfbrowser_init",
        "value": "editor",
        "value_type": "string",
        "category": "features",
        "description": "Minimum role to run rfbrowser init.",
    },
    # Epic EXEC — advanced execution levers. All default OFF (the deliberate
    # security exception to GOV's default-ON convention). Seeded here so admins
    # can toggle them in Settings → Features; the registry default still backs
    # them when the row is absent (e.g. ENV-locked installs).
    {
        "key": "features.executionAdvancedArgs",
        "value": "false",
        "value_type": "bool",
        "category": "features",
        "description": "Show the run dialog's Advanced section: custom robot args, variables, and curated pre-/post-run modifiers + listeners. EDITOR+.",
    },
    {
        "key": "features.executionPreRunModifierUserCode",
        "value": "false",
        "value_type": "bool",
        "category": "features",
        "description": "Allow ADMINs to run user-authored (non-curated) PreRunModifier code — arbitrary code in the execution environment.",
    },
    {
        "key": "features.executionCustomListenerUserCode",
        "value": "false",
        "value_type": "bool",
        "category": "features",
        "description": "Allow ADMINs to attach user-authored (non-curated) Robot Framework listeners — arbitrary code throughout execution.",
    },
    {
        "key": "features.executionPythonPath",
        "value": "false",
        "value_type": "bool",
        "category": "features",
        "description": "Allow ADMINs to add repo-confined --pythonpath entries to a run.",
    },
    {
        "key": "features.executionVariableFile",
        "value": "false",
        "value_type": "bool",
        "category": "features",
        "description": "Allow ADMINs to load a repo-confined --variablefile in a run.",
    },
    {
        "key": "features.executionDataDriver",
        "value": "false",
        "value_type": "bool",
        "category": "features",
        "description": "Enable DataDriver dynamic test generation from a CSV data source.",
    },
    {
        "key": "features.assistant",
        "value": "false",
        "value_type": "bool",
        "category": "features",
        "description": "Show the assistant's prompt on the start page. It sends what users type to the configured AI provider.",
    },
    {
        "key": "features.assistant.role",
        "value": "viewer",
        "value_type": "string",
        "category": "features",
        "description": "Lowest role that may use the assistant (viewer, runner, editor, admin).",
    },
    {
        "key": "features.assistantWebhooks",
        "value": "false",
        "value_type": "bool",
        "category": "features",
        "description": "Let the assistant propose creating, changing, deleting and testing webhooks. A webhook sends run data outside the instance.",
    },
    {
        "key": "features.assistantWebhooks.role",
        "value": "admin",
        "value_type": "string",
        "category": "features",
        "description": "Lowest role that may change webhooks through the assistant (viewer, runner, editor, admin).",
    },
    {
        "key": "features.assistantTestBuilding",
        "value": "false",
        "value_type": "bool",
        "category": "features",
        "description": "Let the assistant start headless sessions on the server against the targets of a repository's target map, to look at the application while it builds tests.",
    },
    {
        "key": "features.assistantTestBuilding.role",
        "value": "editor",
        "value_type": "string",
        "category": "features",
        "description": "Lowest role that may build tests with sessions through the assistant (viewer, runner, editor, admin).",
    },
    {
        "key": "features.assistantAutonomousBuilding",
        "value": "false",
        "value_type": "bool",
        "category": "features",
        "description": "Let a user switch on autonomous building in a conversation: building a test in its workspace and session runs without approving each step. Accepting the change and everything else still asks.",
    },
    {
        "key": "features.assistantAutonomousBuilding.role",
        "value": "editor",
        "value_type": "string",
        "category": "features",
        "description": "Lowest role that may switch on autonomous building in a conversation (viewer, runner, editor, admin).",
    },
    {
        "key": "features.assistantDesktop",
        "value": "false",
        "value_type": "bool",
        "category": "features",
        "description": "Let the assistant drive a Windows program of the target map on the desktop of the computer RoboScope runs on. Each session starts with a click in a browser on that computer; test building must be on.",
    },
    {
        "key": "assistant_sessions_max",
        "value": "3",
        "value_type": "int",
        "category": "ai",
        "description": "Assistant sessions on the server at the same time, on the whole instance.",
    },
    {
        "key": "assistant_session_idle_minutes",
        "value": "15",
        "value_type": "int",
        "category": "ai",
        "description": "Minutes after which an unused assistant session on the server ends.",
    },
    {
        "key": "assistant_tokens_per_conversation",
        "value": "200000",
        "value_type": "int",
        "category": "ai",
        "description": "Token budget of one assistant conversation (0 = no limit).",
    },
    {
        "key": "assistant_tokens_per_user_day",
        "value": "1000000",
        "value_type": "int",
        "category": "ai",
        "description": "Token budget per user and day, UTC (0 = no limit).",
    },
    {
        "key": "assistant_steps_per_answer",
        "value": "40",
        "value_type": "int",
        "category": "ai",
        "description": "Model calls the assistant may make for one answer before it stops.",
    },
    {
        "key": "features.assistantUnattendedRepair",
        "value": "false",
        "value_type": "bool",
        "category": "features",
        "description": "Let a failing scheduled or webhook-triggered run start an unattended repair on repositories that switched it on. It ends in a pull request, a pushed branch or a waiting proposal; nothing is merged.",
    },
    {
        "key": "assistant_repair_tokens",
        "value": "200000",
        "value_type": "int",
        "category": "ai",
        "description": "Token budget of one unattended repair (0 = no limit).",
    },
    {
        "key": "assistant_repairs_per_repo_day",
        "value": "3",
        "value_type": "int",
        "category": "ai",
        "description": "Unattended repairs per repository and day, UTC.",
    },
    {
        "key": "assistant_repair_minutes",
        "value": "30",
        "value_type": "int",
        "category": "ai",
        "description": "Minutes after which an unattended repair ends, its session stopped.",
    },
]


def list_settings(db: Session, category: str | None = None) -> list[AppSetting]:
    """List all application settings.

    Rows in category "internal" (one-time markers like the SECURITY-1
    default-password sweep stamp) are process bookkeeping, not user
    configuration — the Settings UI renders category cards dynamically,
    so they are excluded unless explicitly requested by category.
    """
    query = select(AppSetting).order_by(AppSetting.category, AppSetting.key)
    if category:
        query = query.where(AppSetting.category == category)
    else:
        query = query.where(AppSetting.category != "internal")
    result = db.execute(query)
    return list(result.scalars().all())


def get_setting(db: Session, key: str) -> AppSetting | None:
    """Get a single setting by key."""
    result = db.execute(select(AppSetting).where(AppSetting.key == key))
    return result.scalar_one_or_none()


def get_setting_value(db: Session, key: str, default: str = "") -> str:
    """Get the value of a setting."""
    setting = get_setting(db, key)
    return setting.value if setting else default


def update_settings(db: Session, updates: list[SettingUpdate]) -> list[AppSetting]:
    """Update multiple settings at once."""
    updated: list[AppSetting] = []
    for update in updates:
        setting = get_setting(db, update.key)
        if setting:
            setting.value = update.value
            updated.append(setting)
    db.flush()
    return updated


def seed_default_settings(db: Session) -> None:
    """Create default settings if they don't exist."""
    for default in DEFAULT_SETTINGS:
        existing = get_setting(db, default["key"])
        if existing is None:
            setting = AppSetting(**default)
            db.add(setting)
    db.flush()
