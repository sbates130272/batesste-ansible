# Agent guidance for batesste-ansible

This file captures recurring pitfalls and conventions for AI agents (Claude Code,
Copilot, etc.) working in this repository.

## Adding a new role

Every new role under `roles/` requires **all three** of the following or the CI
and Galaxy publish jobs will fail:

1. **`roles/<role>/README.md`** — Galaxy validates that every role in the
   published collection tarball has its own README.  The file must exist; content
   is not validated by Galaxy but should follow the pattern of existing role
   READMEs (brief description, variables table, example playbook).

2. **Top-level `README.md` Galaxy link** — `check-readme.sh` (run in CI) checks
   that the top-level `README.md` contains a Galaxy docs URL of the form
   `https://galaxy.ansible.com/ui/repo/published/sbates130272/batesste/content/role/<role>/`.
   Add the new role in alphabetical order.

3. **`changelogs/fragments/<role>.yml`** — add a `minor_changes` entry so
   `antsibull-changelog release` picks it up at the next version bump.

Forgetting the per-role `README.md` is an easy mistake: `check-readme.sh` only
checks the top-level file, so CI passes but the Galaxy import then fails at
publish time.  Always create `roles/<role>/README.md` as part of the same PR
that introduces the role.

## Commit and PR conventions

- Conventional commit style: `feat(role)`, `fix(role)`, `chore(release)`, etc.
- All commits must be GPG-signed (`-S`) and include sign-off (`-s`).
- Never push directly to `main` — open a PR even for one-line fixes.
- Write commit messages to `/tmp/batesste-ansible-commit-msg.txt` and use
  `git commit -s -S -F /tmp/batesste-ansible-commit-msg.txt`.

## Release process

1. Write changelog fragments under `changelogs/fragments/`.
2. Bump `version` in `galaxy.yml`.
3. Run `antsibull-changelog release --version <new>` to compile the changelog.
4. Open a PR; merge to `main`.
5. Create and push a signed tag: `git tag -s vX.Y.Z -m "Release vX.Y.Z" && git push origin vX.Y.Z`.
6. The `Collection Build and Publish` workflow publishes to Galaxy and creates a
   GitHub Release automatically on tag push.

## Shell environment

- Use `/etc/profile.d/` for system-wide environment changes — never `~/.bashrc`
  or `~/.profile`.  Hosts use stow-managed dotfiles and those files must not be
  modified by Ansible.
- The `ansible_become` inventory group var overrides the `become:` keyword;
  user-level tasks must also set `vars: ansible_become: false`.
