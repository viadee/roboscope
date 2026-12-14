"""Tests for environment management API endpoints."""

from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import select, text

from src.environments.models import Environment, EnvironmentPackage, EnvironmentVariable
from tests.conftest import auth_header

# Base URL prefix for environment endpoints
URL = "/api/v1/environments"


class TestListEnvironments:
    def test_list_environments_authenticated(self, client, db_session, admin_user):
        # Create some environments directly in the DB
        env = Environment(
            name="test-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()

        response = client.get(URL, headers=auth_header(admin_user))
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1
        assert data[0]["name"] == "test-env"

    def test_list_environments_unauthenticated(self, client):
        response = client.get(URL)
        assert response.status_code == 401


class TestCreateEnvironment:
    @pytest.fixture(autouse=True)
    def _no_real_dispatch(self):
        """POST /environments now dispatches create_venv (HEAL-VENDORED
        day-one seed) — keep the background executor out of unit tests
        so no real `uv venv` runs pollute the machine."""
        with patch("src.environments.router.dispatch_task") as disp:
            disp.return_value = MagicMock(id="fake-task-id")
            self.mock_dispatch = disp
            yield disp

    def test_create_environment_dispatches_venv_creation(self, client, admin_user):
        """Pin: a bare POST /environments MUST dispatch create_venv.
        Without the eager dispatch the venv only materialises lazily on
        the first package install, which skips the vendored heal seed —
        regression found via heal-toggle.spec.ts 2026-07-02."""
        from src.environments.tasks import create_venv

        response = client.post(
            URL,
            json={"name": "dispatch-pin-env", "python_version": "3.12"},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 201
        env_id = response.json()["id"]
        assert any(
            call.args[0] is create_venv and call.args[1] == env_id
            for call in self.mock_dispatch.call_args_list
        ), "POST /environments did not dispatch create_venv"

    def test_create_environment_as_admin(self, client, admin_user):
        response = client.post(
            URL,
            json={
                "name": "new-env",
                "python_version": "3.11",
                "description": "A brand new environment",
            },
            headers=auth_header(admin_user),
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "new-env"
        assert data["python_version"] == "3.11"
        assert data["description"] == "A brand new environment"
        assert data["created_by"] == admin_user.id
        assert "id" in data
        assert "created_at" in data
        assert "updated_at" in data

    def test_create_environment_normalizes_python_version(self, client, admin_user):
        """Python version '3.12.5' should be normalized to '3.12'."""
        response = client.post(
            URL,
            json={"name": "normalized-env", "python_version": "3.12.5"},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 201
        data = response.json()
        assert data["python_version"] == "3.12"

    def test_create_environment_with_registry_urls(self, client, admin_user):
        response = client.post(
            URL,
            json={
                "name": "registry-env",
                "python_version": "3.12",
                "index_url": "https://my-registry.example.com/simple/",
                "extra_index_url": "https://extra.example.com/simple/",
            },
            headers=auth_header(admin_user),
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "registry-env"
        assert data["index_url"] == "https://my-registry.example.com/simple/"
        assert data["extra_index_url"] == "https://extra.example.com/simple/"

    def test_create_environment_invalid_python_version(self, client, admin_user):
        """Invalid Python version should return 422."""
        response = client.post(
            URL,
            json={"name": "bad-version-env", "python_version": "3.8"},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 422

    def test_create_environment_non_numeric_version(self, client, admin_user):
        """Non-numeric version string should return 422."""
        response = client.post(
            URL,
            json={"name": "bad-version-env2", "python_version": "latest"},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 422

    def test_create_environment_prerelease_warning(self, client, admin_user):
        """Python 3.14 should succeed but include a version warning."""
        response = client.post(
            URL,
            json={"name": "prerelease-env", "python_version": "3.14"},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 201
        data = response.json()
        assert data["python_version"] == "3.14"
        assert data["python_version_warning"] is not None
        assert "very new" in data["python_version_warning"]

    def test_create_environment_stable_no_warning(self, client, admin_user):
        """Python 3.12 should succeed without a version warning."""
        response = client.post(
            URL,
            json={"name": "stable-env", "python_version": "3.12"},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 201
        data = response.json()
        assert data["python_version_warning"] is None

    def test_create_environment_registry_urls_default_none(self, client, admin_user):
        response = client.post(
            URL,
            json={"name": "no-registry-env", "python_version": "3.12"},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 201
        data = response.json()
        assert data["index_url"] is None
        assert data["extra_index_url"] is None

    def test_create_environment_as_viewer_forbidden(self, client, viewer_user):
        response = client.post(
            URL,
            json={"name": "viewer-env"},
            headers=auth_header(viewer_user),
        )
        assert response.status_code == 403

    def test_create_environment_as_runner_forbidden(self, client, runner_user):
        response = client.post(
            URL,
            json={"name": "runner-env"},
            headers=auth_header(runner_user),
        )
        assert response.status_code == 403


class TestGetEnvironment:
    def test_get_environment(self, client, db_session, admin_user):
        env = Environment(
            name="detail-env",
            python_version="3.12",
            description="Detailed",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        response = client.get(
            f"{URL}/{env.id}",
            headers=auth_header(admin_user),
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == env.id
        assert data["name"] == "detail-env"
        assert data["description"] == "Detailed"

    def test_get_environment_not_found(self, client, admin_user):
        response = client.get(
            f"{URL}/99999",
            headers=auth_header(admin_user),
        )
        assert response.status_code == 404

    def test_get_environment_unauthenticated(self, client, db_session, admin_user):
        env = Environment(
            name="unauth-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        response = client.get(f"{URL}/{env.id}")
        assert response.status_code == 401


class TestUpdateEnvironment:
    def test_update_environment_as_admin(self, client, db_session, admin_user):
        env = Environment(
            name="update-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        response = client.patch(
            f"{URL}/{env.id}",
            json={"name": "renamed-env", "description": "Now updated"},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "renamed-env"
        assert data["description"] == "Now updated"

    def test_update_environment_not_found(self, client, admin_user):
        response = client.patch(
            f"{URL}/99999",
            json={"name": "ghost"},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 404

    def test_update_environment_as_viewer_forbidden(
        self, client, db_session, admin_user, viewer_user
    ):
        env = Environment(
            name="no-update-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        response = client.patch(
            f"{URL}/{env.id}",
            json={"name": "hacked"},
            headers=auth_header(viewer_user),
        )
        assert response.status_code == 403


class TestDeleteEnvironment:
    def test_delete_environment_as_admin(self, client, db_session, admin_user):
        env = Environment(
            name="delete-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        response = client.delete(
            f"{URL}/{env.id}",
            headers=auth_header(admin_user),
        )
        assert response.status_code == 204

        # Confirm it's gone
        get_response = client.get(
            f"{URL}/{env.id}",
            headers=auth_header(admin_user),
        )
        assert get_response.status_code == 404

    def test_delete_environment_not_found(self, client, admin_user):
        response = client.delete(
            f"{URL}/99999",
            headers=auth_header(admin_user),
        )
        assert response.status_code == 404

    def test_delete_environment_as_runner_forbidden(
        self, client, db_session, admin_user, runner_user
    ):
        env = Environment(
            name="no-delete-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        response = client.delete(
            f"{URL}/{env.id}",
            headers=auth_header(runner_user),
        )
        assert response.status_code == 403

    def test_delete_environment_as_viewer_forbidden(
        self, client, db_session, admin_user, viewer_user
    ):
        env = Environment(
            name="no-delete-viewer-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        response = client.delete(
            f"{URL}/{env.id}",
            headers=auth_header(viewer_user),
        )
        assert response.status_code == 403


class TestCloneEnvironment:
    def test_clone_environment(self, client, db_session, admin_user):
        env = Environment(
            name="original-env",
            python_version="3.11",
            docker_image="python:3.11",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        # Add a package and variable to the source
        pkg = EnvironmentPackage(
            environment_id=env.id,
            package_name="requests",
            version="2.31.0",
        )
        var = EnvironmentVariable(
            environment_id=env.id,
            key="MY_VAR",
            value="my_value",
        )
        db_session.add_all([pkg, var])
        db_session.flush()

        response = client.post(
            f"{URL}/{env.id}/clone",
            params={"new_name": "cloned-env"},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "cloned-env"
        assert data["python_version"] == "3.11"
        assert data["docker_image"] == "python:3.11"
        assert data["description"] == "Clone of original-env"

        # Verify packages were cloned
        pkg_response = client.get(
            f"{URL}/{data['id']}/packages",
            headers=auth_header(admin_user),
        )
        assert pkg_response.status_code == 200
        cloned_packages = pkg_response.json()
        assert len(cloned_packages) == 1
        assert cloned_packages[0]["package_name"] == "requests"

        # Verify variables were cloned
        var_response = client.get(
            f"{URL}/{data['id']}/variables",
            headers=auth_header(admin_user),
        )
        assert var_response.status_code == 200
        cloned_vars = var_response.json()
        assert len(cloned_vars) == 1
        assert cloned_vars[0]["key"] == "MY_VAR"

    def test_clone_environment_not_found(self, client, admin_user):
        response = client.post(
            f"{URL}/99999/clone",
            params={"new_name": "ghost-clone"},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 404


class TestPackages:
    def test_list_packages(self, client, db_session, admin_user):
        env = Environment(
            name="pkg-list-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        pkg = EnvironmentPackage(
            environment_id=env.id,
            package_name="flask",
            version="3.0.0",
        )
        db_session.add(pkg)
        db_session.flush()

        response = client.get(
            f"{URL}/{env.id}/packages",
            headers=auth_header(admin_user),
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["package_name"] == "flask"
        assert data[0]["version"] == "3.0.0"

    def test_listing_keeps_a_package_queued_behind_another_task_pending(
        self, client, db_session, admin_user
    ):
        # Found in the real-path trial: a second install waits in the one-worker queue
        # (its task has not started); the UI's next listing marked it failed.
        env = Environment(name="queued-env", python_version="3.12", created_by=admin_user.id)
        db_session.add(env)
        db_session.flush()
        db_session.add(EnvironmentPackage(environment_id=env.id, package_name="queued"))
        db_session.add(
            EnvironmentPackage(
                environment_id=env.id, package_name="crashed", install_status="installing"
            )
        )
        db_session.flush()

        response = client.get(f"{URL}/{env.id}/packages", headers=auth_header(admin_user))

        status = {p["package_name"]: p["install_status"] for p in response.json()}
        # An install that started and has no running task any more did crash.
        assert status == {"queued": "pending", "crashed": "failed"}

    def test_list_packages_env_not_found(self, client, admin_user):
        response = client.get(
            f"{URL}/99999/packages",
            headers=auth_header(admin_user),
        )
        assert response.status_code == 404

    @patch("src.environments.router.dispatch_task")
    def test_add_package(self, mock_dispatch, client, db_session, admin_user):
        mock_dispatch.return_value = MagicMock(id="fake-task-id")

        env = Environment(
            name="pkg-add-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        response = client.post(
            f"{URL}/{env.id}/packages",
            json={"package_name": "requests", "version": "2.31.0"},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 201
        data = response.json()
        assert data["package_name"] == "requests"
        assert data["version"] == "2.31.0"
        assert data["environment_id"] == env.id

    @patch("src.environments.router.dispatch_task")
    def test_add_package_env_not_found(self, mock_dispatch, client, admin_user):
        mock_dispatch.return_value = MagicMock(id="fake-task-id")

        response = client.post(
            f"{URL}/99999/packages",
            json={"package_name": "requests"},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 404

    @patch("src.environments.router.dispatch_task")
    def test_remove_package(self, mock_dispatch, client, db_session, admin_user):
        mock_dispatch.return_value = MagicMock(id="fake-task-id")

        env = Environment(
            name="pkg-rm-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        pkg = EnvironmentPackage(
            environment_id=env.id,
            package_name="old-pkg",
            version="1.0.0",
        )
        db_session.add(pkg)
        db_session.flush()

        response = client.delete(
            f"{URL}/{env.id}/packages/old-pkg",
            headers=auth_header(admin_user),
        )
        assert response.status_code == 204

    @patch("src.environments.router.dispatch_task")
    def test_remove_package_env_not_found(self, mock_dispatch, client, admin_user):
        mock_dispatch.return_value = MagicMock(id="fake-task-id")

        response = client.delete(
            f"{URL}/99999/packages/nope",
            headers=auth_header(admin_user),
        )
        assert response.status_code == 404


class TestVariables:
    def test_list_variables(self, client, db_session, admin_user):
        env = Environment(
            name="var-list-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        var = EnvironmentVariable(
            environment_id=env.id,
            key="MY_VAR",
            value="hello",
            is_secret=False,
        )
        db_session.add(var)
        db_session.flush()

        response = client.get(
            f"{URL}/{env.id}/variables",
            headers=auth_header(admin_user),
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["key"] == "MY_VAR"
        assert data[0]["value"] == "hello"
        assert data[0]["is_secret"] is False

    def test_list_variables_secrets_masked(self, client, db_session, admin_user):
        env = Environment(
            name="var-mask-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        secret_var = EnvironmentVariable(
            environment_id=env.id,
            key="SECRET_KEY",
            value="super-secret-value",
            is_secret=True,
        )
        plain_var = EnvironmentVariable(
            environment_id=env.id,
            key="PLAIN_KEY",
            value="plain-value",
            is_secret=False,
        )
        db_session.add_all([secret_var, plain_var])
        db_session.flush()

        response = client.get(
            f"{URL}/{env.id}/variables",
            headers=auth_header(admin_user),
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2

        # Variables are ordered by key
        plain = next(v for v in data if v["key"] == "PLAIN_KEY")
        secret = next(v for v in data if v["key"] == "SECRET_KEY")

        assert plain["value"] == "plain-value"
        assert plain["is_secret"] is False

        # Secret value should be masked
        assert secret["value"] == "********"
        assert secret["is_secret"] is True

    def test_list_variables_env_not_found(self, client, admin_user):
        response = client.get(
            f"{URL}/99999/variables",
            headers=auth_header(admin_user),
        )
        assert response.status_code == 404

    def test_add_variable(self, client, db_session, admin_user):
        env = Environment(
            name="var-add-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        response = client.post(
            f"{URL}/{env.id}/variables",
            json={"key": "NEW_VAR", "value": "new_value", "is_secret": False},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 201
        data = response.json()
        assert data["key"] == "NEW_VAR"
        assert data["value"] == "new_value"
        assert data["is_secret"] is False
        assert data["environment_id"] == env.id

    def test_add_secret_variable(self, client, db_session, admin_user):
        env = Environment(
            name="var-add-secret-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        response = client.post(
            f"{URL}/{env.id}/variables",
            json={"key": "TOKEN", "value": "abc123", "is_secret": True},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 201
        data = response.json()
        assert data["key"] == "TOKEN"
        assert data["is_secret"] is True

    def test_add_variable_env_not_found(self, client, admin_user):
        response = client.post(
            f"{URL}/99999/variables",
            json={"key": "X", "value": "Y"},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 404

    def test_add_variable_as_viewer_forbidden(self, client, db_session, admin_user, viewer_user):
        env = Environment(
            name="var-viewer-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        response = client.post(
            f"{URL}/{env.id}/variables",
            json={"key": "NOPE", "value": "denied"},
            headers=auth_header(viewer_user),
        )
        assert response.status_code == 403


class TestPackageInstallStatus:
    """Tests for package install_status and install_error tracking."""

    @patch("src.environments.router.dispatch_task")
    def test_install_package_sets_pending_status(
        self, mock_dispatch, client, db_session, admin_user
    ):
        """Newly installed package should have install_status='pending' by default."""
        mock_dispatch.return_value = MagicMock(id="fake-task-id")

        env = Environment(
            name="status-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        response = client.post(
            f"{URL}/{env.id}/packages",
            json={"package_name": "requests", "version": "2.31.0"},
            headers=auth_header(admin_user),
        )
        assert response.status_code == 201
        data = response.json()
        assert data["install_status"] == "pending"
        assert data["install_error"] is None

    def test_install_package_failure_sets_error(self, db_session):
        """When pip install fails, install_status should be 'failed' and install_error populated."""
        env = Environment(
            name="fail-env",
            python_version="3.12",
            venv_path="/tmp/fake-venv",
            created_by=1,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        pkg = EnvironmentPackage(
            environment_id=env.id,
            package_name="nonexistent-pkg",
            install_status="pending",
        )
        db_session.add(pkg)
        db_session.flush()
        db_session.refresh(pkg)

        # Simulate what the task does on failure
        pkg.install_status = "failed"
        pkg.install_error = "ERROR: No matching distribution found for nonexistent-pkg"
        db_session.flush()

        assert pkg.install_status == "failed"
        assert "No matching distribution" in pkg.install_error

    @patch("src.environments.router.dispatch_task")
    def test_retry_endpoint_resets_status(self, mock_dispatch, client, db_session, admin_user):
        """POST retry on a failed package should reset status to 'pending' and dispatch task."""
        mock_dispatch.return_value = MagicMock(id="fake-task-id")

        env = Environment(
            name="retry-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        pkg = EnvironmentPackage(
            environment_id=env.id,
            package_name="some-package",
            version="1.0.0",
            install_status="failed",
            install_error="pip install failed",
        )
        db_session.add(pkg)
        db_session.flush()

        response = client.post(
            f"{URL}/{env.id}/packages/some-package/retry",
            headers=auth_header(admin_user),
        )
        assert response.status_code == 200
        data = response.json()
        assert data["install_status"] == "pending"
        assert data["install_error"] is None
        assert data["package_name"] == "some-package"

        # Verify task was dispatched
        mock_dispatch.assert_called_once()

    @patch("src.environments.router.dispatch_task")
    def test_retry_endpoint_package_not_found(self, mock_dispatch, client, db_session, admin_user):
        """Retry on a non-existent package should return 404."""
        mock_dispatch.return_value = MagicMock(id="fake-task-id")

        env = Environment(
            name="retry-404-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        response = client.post(
            f"{URL}/{env.id}/packages/nonexistent/retry",
            headers=auth_header(admin_user),
        )
        assert response.status_code == 404

    @patch("src.environments.router.dispatch_task")
    def test_install_package_twice_reuses_existing_record(
        self, mock_dispatch, client, db_session, admin_user
    ):
        """Installing the same package a second time must not create a duplicate row.

        Previously a second POST would create a new EnvironmentPackage row; then
        retry / upgrade queries using scalar_one_or_none() would raise
        MultipleResultsFound → 500 Internal Server Error (GitHub #42).
        """
        mock_dispatch.return_value = MagicMock(id="fake-task-id")

        env = Environment(
            name="dedup-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        # First install — creates the row
        resp1 = client.post(
            f"{URL}/{env.id}/packages",
            json={"package_name": "requests", "version": "2.31.0"},
            headers=auth_header(admin_user),
        )
        assert resp1.status_code == 201
        pkg_id_first = resp1.json()["id"]

        # Simulate a failed install so the user would try again
        db_session.execute(
            text("UPDATE environment_packages SET install_status='failed' WHERE id=:id"),
            {"id": pkg_id_first},
        )
        db_session.commit()

        # Second install of the same package — must reuse the existing row
        resp2 = client.post(
            f"{URL}/{env.id}/packages",
            json={"package_name": "requests", "version": "2.32.0"},
            headers=auth_header(admin_user),
        )
        assert resp2.status_code == 201
        pkg_id_second = resp2.json()["id"]

        # Same DB row, not a new one
        assert pkg_id_first == pkg_id_second

        # Status reset to pending, version updated
        assert resp2.json()["install_status"] == "pending"
        assert resp2.json()["version"] == "2.32.0"

        # Exactly one row in DB for this package
        rows = (
            db_session.execute(
                select(EnvironmentPackage).where(
                    EnvironmentPackage.environment_id == env.id,
                    EnvironmentPackage.package_name == "requests",
                )
            )
            .scalars()
            .all()
        )
        assert len(rows) == 1

    @patch("src.environments.router.dispatch_task")
    def test_retry_after_failed_install_does_not_500(
        self, mock_dispatch, client, db_session, admin_user
    ):
        """Retry on a failed package (the scenario from GitHub #42) must succeed.

        The root cause was scalar_one_or_none() raising MultipleResultsFound when
        duplicate rows existed.  With the upsert fix + unique constraint this can no
        longer happen, but the endpoint should work correctly in all cases.
        """
        mock_dispatch.return_value = MagicMock(id="fake-task-id")

        env = Environment(
            name="retry-ok-env",
            python_version="3.12",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        pkg = EnvironmentPackage(
            environment_id=env.id,
            package_name="robotframework",
            install_status="failed",
            install_error="some error",
        )
        db_session.add(pkg)
        db_session.flush()

        response = client.post(
            f"{URL}/{env.id}/packages/robotframework/retry",
            headers=auth_header(admin_user),
        )
        assert response.status_code == 200
        assert response.json()["install_status"] == "pending"
        assert response.json()["install_error"] is None


class TestRfLibraries:
    """Tests for the RF keyword library scan endpoint."""

    @patch("src.environments.router.pip_list_installed")
    def test_rf_libraries_returns_known_libraries(
        self, mock_pip_list, client, db_session, admin_user
    ):
        mock_pip_list.return_value = [
            {"name": "robotframework", "version": "7.0"},
            {"name": "robotframework-seleniumlibrary", "version": "6.2.0"},
            {"name": "requests", "version": "2.31.0"},
        ]

        env = Environment(
            name="rf-lib-env",
            python_version="3.12",
            venv_path="/tmp/fake-venv",
            created_by=admin_user.id,
        )
        db_session.add(env)
        db_session.flush()
        db_session.refresh(env)

        response = client.get(
            f"{URL}/{env.id}/packages/rf-libraries",
            headers=auth_header(admin_user),
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["library_name"] == "SeleniumLibrary"
        assert data[0]["package_name"] == "robotframework-seleniumlibrary"

    def test_rf_libraries_env_not_found(self, client, admin_user):
        response = client.get(
            f"{URL}/99999/packages/rf-libraries",
            headers=auth_header(admin_user),
        )
        assert response.status_code == 404
