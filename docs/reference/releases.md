# Releases and updates

Releases work like shift-mox:

- **auto-release** starts a release after each of your merged PRs and every Monday for
  bot updates. The bump comes from PR labels: `release:major`, `release:minor`, else patch.
  Label a PR `no-release` to hold it back.
- **release** runs the lint workflow on the commit, then builds and publishes:

    | Release file / output | What |
    |---|---|
    | `kubemox-X.Y.Z-py3-none-any.whl`, `kubemox-X.Y.Z.tar.gz` | the Python package (CLI + controller) |
    | `kubemox-deploy-X.Y.Z.tar.gz` | `deploy/` with the image pinned to `X.Y.Z` — edit and `kubectl apply -k .` |
    | `kubemox-install-X.Y.Z.yaml` | the same, rendered with the example config (for reference / diffing) |
    | `SHA256SUMS` | checksums of the files above |
    | `ghcr.io/jwklijnsma/kubemox:X.Y.Z`, `:X.Y`, `:latest` | the image |

    Notes are generated from the merged PRs, with install commands on top.

## Making a release

=== "Run workflow"

    **Actions › release › Run workflow**: pick `patch` / `minor` / `major` or type an exact
    version. Tick **dry run** to build everything and see the notes without tagging or pushing.

=== "Push a tag"

    ```bash
    git checkout main && git pull
    git tag v0.2.0 && git push origin v0.2.0
    ```

    The tagged commit must be on `main`. The workflow builds and publishes the release
    for that tag.

=== "Automatic"

    `auto-release.yml` starts a patch release after each of your merged PRs and every
    Monday, when `main` has new commits.
- **Renovate** (`renovate.yml`, needs the `RENOVATE_TOKEN` secret) opens dependency PRs;
  **automerge** merges patch/minor ones when every check passes.

!!! warning "kubespray is not auto-updated"
    `KUBESPRAY_VERSION` must match your cluster, so it is a build argument / variable you
    change yourself when you upgrade the cluster.
