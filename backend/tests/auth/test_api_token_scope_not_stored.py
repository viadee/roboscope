"""A scoped API token limits the request; it never changes its owner's stored role.

Regression (chat-first security review): ``_authenticate_api_token`` set
``user.role = token.role`` on the session's object, and the request's commit
wrote it, so an ADMIN who called the API once with a RUNNER-scoped token was
stored as RUNNER from then on.
"""

from sqlalchemy import text

from src.webhooks.service import create_api_token
from tests.conftest import auth_header


def _stored_role(db_session, user) -> str:
    return db_session.execute(text("SELECT role FROM users WHERE id = :i"), {"i": user.id}).scalar()


def test_a_runner_token_limits_the_request_but_the_owner_stays_admin(
    client, db_session, admin_user
):
    _, raw = create_api_token(db_session, "ci", "runner", admin_user.id)
    db_session.commit()
    token = {"Authorization": f"Bearer {raw}"}

    # The scope holds for the token's requests (ADMIN-only endpoint).
    assert client.get("/api/v1/audit", headers=token).status_code == 403
    # A token request that commits (last-used timestamp at least).
    assert client.get("/api/v1/repos", headers=token).status_code == 200
    db_session.commit()

    assert _stored_role(db_session, admin_user) == "admin"
    # The owner's next browser request (its own session in production).
    db_session.expire_all()
    assert client.get("/api/v1/audit", headers=auth_header(admin_user)).status_code == 200
