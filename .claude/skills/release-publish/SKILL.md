---
name: release-publish
description: Finalize a release by merging the release branch into main and publishing a tagged GitHub release. Run this skill after release-tasks is complete. Also holds the CLI release to PyPI (tag cli-v*) and its one-time PyPI setup.
---

# Release Publish

Run this skill after **release-tasks** has been completed successfully.

## 1. Merge the Release Branch into Main

Merge the release branch into `main` using a merge commit so the release is clearly visible in the history:

```bash
git checkout main
git merge --no-ff release-<version>
git push origin main
```

## 2. Publish the Release

Create a Git tag for the new version, push it to the remote, and create a GitHub release with the changelog entry for this version:

```bash
git tag v<version>
git push origin v<version>
```

## 3. Upload Distribution ZIPs

Attach the distribution ZIP archives (built during release-tasks step 9) to the GitHub release.
The Windows ZIP is built by CI on a Windows runner; download it from the workflow artifacts if not built locally.

```bash
gh release upload v<version> dist/roboscope-offline-linux.zip
gh release upload v<version> dist/roboscope-offline-macos-arm64.zip
gh release upload v<version> dist/roboscope-offline-macos-x86_64.zip
gh release upload v<version> dist/roboscope-offline-windows.zip
gh release upload v<version> dist/roboscope-online.zip
```

Only upload ZIPs that were successfully built. If a platform build failed, note it in the release description.

## CLI release to PyPI

The CLI `robotframework-roboscope` (`cli/`) is released on its own, independent of the
app version, by `.github/workflows/cli-publish.yml`. It uses PyPI trusted publishing
(OIDC): no PyPI token exists in the repository or its secrets.

### One-time setup (project owner, before the first release)

1. On GitHub, **Settings → Environments → New environment**, name `pypi`. Recommended:
   add yourself as a required reviewer, so every publish waits for a click, and limit
   deployment tags to `cli-v*`.
2. On pypi.org, signed in with the account that will own the project:
   **Your account → Publishing → Add a new pending publisher → GitHub**, with exactly
   - PyPI Project Name: `robotframework-roboscope`
   - Owner: `viadee`
   - Repository name: `roboscope`
   - Workflow name: `cli-publish.yml`
   - Environment name: `pypi`

   A pending publisher does not reserve the name; the first successful publish creates
   the project. Afterwards the publisher appears under the project's **Settings →
   Publishing**. Renaming the workflow file or the environment breaks publishing until
   the publisher is updated there.

### Each release

1. Bump `version` in `cli/pyproject.toml` (PyPI never accepts the same version twice)
   and merge to `main`.
2. Tag that commit on `main` and push the tag:

   ```bash
   git tag cli-v<version>        # e.g. cli-v0.1.0 for version = "0.1.0"
   git push origin cli-v<version>
   ```

3. The workflow fails unless the tag without `cli-v` equals the version in
   `cli/pyproject.toml`, then runs Gate 9 (`cli-gate.yml`), builds the sdist and wheel,
   runs `twine check --strict`, and publishes from the `pypi` environment.
4. Check: `pip install robotframework-roboscope==<version>` in a clean environment, then
   `roboscope --version`.

A wrong tag is deleted and pushed again (`git push origin :refs/tags/cli-v<version>`);
a version already on PyPI cannot be replaced, only followed by a new one.
