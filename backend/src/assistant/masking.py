"""Masking before content reaches the model or the stored conversation (#96).

Which secrets: one response can involve several environments or none (a list of
repositories, of environments), so the mask is not "the run's environment" but
every secret the instance holds: the values of every environment variable marked
secret, in every environment; webhook signing secrets; model provider API keys;
repositories' hosting tokens.
Plus credentials embedded in URLs (`https://user:token@host`, as in a
repository's `git_url` or an environment's `index_url`), masked by shape, since
no table lists them. The token is the shared core's `***`, as in the CLI.

A `Masker` is built once per request (a turn, an approval) and dropped with it:
the decrypted values live no longer than the request that needs them, and are
never cached across requests.
"""

import json
import re
from collections.abc import Callable

from roboscope.masking import MASK, whole_values
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.encryption import decrypt_api_key
from src.ai.models import AiProvider
from src.encryption import decrypt_value
from src.environments.models import EnvironmentVariable
from src.environments.service import decrypt_variable_value
from src.webhooks.models import Webhook

# The userinfo of a URL, `user:token@` or `token@`: anything after `://` up to an
# `@` that comes before the host's first `/`. A URL cut before its `@` (at the
# end of a cut response) is not found: the assistant masks before it cuts.
_USERINFO = re.compile(r"(?<=://)[^\s/@\"'<>\\]+@")

# ponytail: a value this short is masked nowhere, since masking "1" or "true"
# in every result would garble ids and JSON for every user of the instance; a
# secret that short is guessable anyway. Raise it if that trade is wrong.
MIN_SECRET_CHARS = 4

Masker = Callable[[str], str]


def _decrypted(values, decrypt) -> list[str]:
    """Each value decrypted; one that fails to decrypt is skipped (its
    ciphertext is what the endpoints return anyway)."""
    out = []
    for value in values:
        try:
            out.append(decrypt(value))
        except Exception:
            continue
    return out


def secret_values(db: Session) -> list[str]:
    """Plaintext of every secret the instance holds."""
    values = _decrypted(
        db.scalars(select(EnvironmentVariable).where(EnvironmentVariable.is_secret)),
        decrypt_variable_value,
    )
    values += db.scalars(select(Webhook.secret).where(Webhook.secret.is_not(None)))
    values += _decrypted(
        db.scalars(
            select(AiProvider.api_key_encrypted).where(AiProvider.api_key_encrypted.is_not(None))
        ),
        decrypt_api_key,
    )
    values += hosting_tokens(db)
    return [v for v in values if v and len(v) >= MIN_SECRET_CHARS]


def hosting_tokens(db: Session) -> list[str]:
    """Plaintext of every repository's hosting token (#118)."""
    from src.repos.models import Repository

    rows = db.scalars(select(Repository.hosting_token).where(Repository.hosting_token.is_not(None)))
    return _decrypted(rows, decrypt_value)


def mask_urls(text: str) -> str:
    """`text` with the credentials of every URL in it masked (no database needed)."""
    return _USERINFO.sub(f"{MASK}@", text) if text else text


def masker(db: Session) -> Masker:
    """A function masking the instance's secrets and URL credentials in a text."""
    values = whole_values(secret_values(db))
    return lambda text: mask_urls(values(text)) if text else text


def mask_calls(calls: list[dict] | None, mask: Masker) -> list[dict] | None:
    """Stored tool calls `[{id, name, arguments}]` with their arguments masked."""
    return calls and [{**c, "arguments": _mask_json(c["arguments"], mask)} for c in calls]


def _mask_json(value: dict, mask: Masker) -> dict:
    """A JSON object with its text masked. A secret that spans JSON syntax
    breaks the shape: then the masked text, as the only field."""
    text = mask(json.dumps(value))
    try:
        return json.loads(text)
    except ValueError:
        return {"masked": text}
