"""Masking before content reaches the model or the stored conversation (#96).

Which secrets: one response can involve several environments or none (a list of
repositories, of environments), so the mask is not "the run's environment" but
every secret the instance holds: the values of every environment variable marked
secret, in every environment; webhook signing secrets; model provider API keys.
Plus credentials embedded in URLs (`https://user:token@host`, as in a
repository's `git_url` or an environment's `index_url`), masked by shape, since
no table lists them. The token is the shared core's `***`, as in the CLI.

A `Masker` is built once per request (a turn, an approval) and dropped with it:
the decrypted values live no longer than the request that needs them, and are
never cached across requests.
"""

import re
from collections.abc import Callable

from roboscope.masking import MASK, whole_values
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.encryption import decrypt_api_key
from src.ai.models import AiProvider
from src.environments.models import EnvironmentVariable
from src.environments.service import decrypt_variable_value
from src.webhooks.models import Webhook

# The userinfo of a URL, `user:token@` or `token@`: anything after `://` up to an
# `@` that comes before the host's first `/`. A URL cut before its `@` (at the
# end of a cut response) is not found: the assistant masks before it cuts.
_USERINFO = re.compile(r"(?<=://)[^\s/@\"'<>\\]+@")

Masker = Callable[[str], str]


def secret_values(db: Session) -> list[str]:
    """Plaintext of every secret the instance holds. A value that fails to
    decrypt is skipped (its ciphertext is what the endpoints return anyway)."""
    values = []
    for var in db.scalars(select(EnvironmentVariable).where(EnvironmentVariable.is_secret)):
        try:
            values.append(decrypt_variable_value(var))
        except Exception:
            continue
    values += db.scalars(select(Webhook.secret).where(Webhook.secret.is_not(None)))
    for key in db.scalars(
        select(AiProvider.api_key_encrypted).where(AiProvider.api_key_encrypted.is_not(None))
    ):
        try:
            values.append(decrypt_api_key(key))
        except Exception:
            continue
    return values


def masker(db: Session) -> Masker:
    """A function masking the instance's secrets and URL credentials in a text."""
    values = whole_values(secret_values(db))
    return lambda text: _USERINFO.sub(f"{MASK}@", values(text)) if text else text
