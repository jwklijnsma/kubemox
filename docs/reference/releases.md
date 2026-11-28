# Releases and updates

Releases work like shift-mox:

- **auto-release** starts a release after each of your merged PRs and every Monday for
  bot updates. The bump comes from PR labels: `release:major`, `release:minor`, else patch.
  Label a PR `no-release` to hold it back.
- **release** tags `vX.Y.Z` only on a commit that passes the lint workflow, writes notes
  from the merged PRs and pushes `ghcr.io/jwklijnsma/kubemox:X.Y.Z`, `:X.Y` and `:latest`.
  By hand: **Actions › release › Run workflow** (with a dry-run option).
- **Renovate** (`renovate.yml`, needs the `RENOVATE_TOKEN` secret) opens dependency PRs;
  **automerge** merges patch/minor ones when every check passes.

!!! warning "kubespray is not auto-updated"
    `KUBESPRAY_VERSION` must match your cluster, so it is a build argument / variable you
    change yourself when you upgrade the cluster.
