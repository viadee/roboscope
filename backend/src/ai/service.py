"""AI module business logic — provider and job CRUD."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.encryption import encrypt_api_key
from src.ai.models import AiJob, AiProvider
from src.ai.schemas import AiProviderCreate, AiProviderUpdate

# ---------------------------------------------------------------------------
# Provider CRUD
# ---------------------------------------------------------------------------


def create_provider(db: Session, data: AiProviderCreate, user_id: int) -> AiProvider:
    """Create a new LLM provider configuration."""
    provider = AiProvider(
        name=data.name,
        provider_type=data.provider_type,
        api_base_url=data.api_base_url,
        api_key_encrypted=encrypt_api_key(data.api_key) if data.api_key else None,
        model_name=data.model_name,
        temperature=data.temperature,
        max_tokens=data.max_tokens,
        is_default=data.is_default,
        supports_tools=data.supports_tools,
        assistant_opt_in=data.assistant_opt_in,
        created_by=user_id,
    )
    # If marked as default, unset other defaults
    if data.is_default:
        _unset_defaults(db)
    db.add(provider)
    db.flush()
    return provider


def update_provider(db: Session, provider_id: int, data: AiProviderUpdate) -> AiProvider | None:
    """Update an existing provider."""
    provider = db.execute(
        select(AiProvider).where(AiProvider.id == provider_id)
    ).scalar_one_or_none()
    if not provider:
        return None

    if data.name is not None:
        provider.name = data.name
    if data.provider_type is not None:
        provider.provider_type = data.provider_type
    if data.api_base_url is not None:
        provider.api_base_url = data.api_base_url
    if data.api_key is not None:
        provider.api_key_encrypted = encrypt_api_key(data.api_key) if data.api_key else None
    if data.model_name is not None:
        provider.model_name = data.model_name
    if data.temperature is not None:
        provider.temperature = data.temperature
    if data.max_tokens is not None:
        provider.max_tokens = data.max_tokens
    if data.is_default is not None:
        if data.is_default:
            _unset_defaults(db)
        provider.is_default = data.is_default
    if data.supports_tools is not None:
        provider.supports_tools = data.supports_tools
    if data.assistant_opt_in is not None:
        provider.assistant_opt_in = data.assistant_opt_in

    db.flush()
    return provider


def delete_provider(db: Session, provider_id: int) -> bool:
    """Delete a provider. Returns True if found and deleted."""
    provider = db.execute(
        select(AiProvider).where(AiProvider.id == provider_id)
    ).scalar_one_or_none()
    if not provider:
        return False
    db.delete(provider)
    db.flush()
    return True


def list_providers(db: Session) -> list[AiProvider]:
    """List all providers."""
    return list(db.execute(select(AiProvider).order_by(AiProvider.name)).scalars().all())


def get_provider(db: Session, provider_id: int) -> AiProvider | None:
    """Get a single provider by ID."""
    return db.execute(select(AiProvider).where(AiProvider.id == provider_id)).scalar_one_or_none()


def get_default_provider(db: Session) -> AiProvider | None:
    """Get the default provider."""
    return db.execute(
        select(AiProvider).where(AiProvider.is_default.is_(True))
    ).scalar_one_or_none()


def _unset_defaults(db: Session) -> None:
    """Unset is_default on all providers."""
    providers = (
        db.execute(select(AiProvider).where(AiProvider.is_default.is_(True))).scalars().all()
    )
    for p in providers:
        p.is_default = False


# ---------------------------------------------------------------------------
# Job CRUD
# ---------------------------------------------------------------------------


def create_job(
    db: Session,
    job_type: str,
    repository_id: int,
    provider_id: int,
    spec_path: str,
    target_path: str | None,
    user_id: int,
) -> AiJob:
    """Create a new AI job record."""
    job = AiJob(
        job_type=job_type,
        status="pending",
        repository_id=repository_id,
        provider_id=provider_id,
        spec_path=spec_path,
        target_path=target_path,
        triggered_by=user_id,
    )
    db.add(job)
    db.flush()
    return job


def get_job(db: Session, job_id: int) -> AiJob | None:
    """Get a job by ID."""
    return db.execute(select(AiJob).where(AiJob.id == job_id)).scalar_one_or_none()
