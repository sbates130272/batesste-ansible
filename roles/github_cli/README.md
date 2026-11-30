# github_cli

Shared utility role that installs the GitHub CLI (`gh`) from GitHub's
official APT repository (`https://cli.github.com/packages`) and keeps it
at the latest release.

Ubuntu's own `gh` package is frozen at an old upstream release (2.46.0 on
26.04), where `gh pr edit` fails on the retired Projects (classic) GraphQL
field. A host that already has the Ubuntu package is upgraded in place.

Used by `fave_packages` and `git_setup` via `include_role`.

## What it does

1. Ensures `/etc/apt/keyrings` exists.
2. Downloads `githubcli-archive-keyring.gpg` into it (re-checked on every
   run, so a rotated key is picked up).
3. Adds `/etc/apt/sources.list.d/github-cli.sources` (deb822) for the
   host's dpkg architecture, installing `python3-debian` for the module,
   and removes the `github-cli.list` earlier releases wrote.
4. Updates the apt cache and installs `gh` with `state: latest`.

The role needs root and never touches `~/.config/gh`, so existing logins
and tokens are kept.

## TLS-inspecting proxies

Behind a proxy such as ZScaler the keyring download and `apt update` need
the proxy's root CA in the system trust store. `user_setup` installs it
(`user_setup_install_amd_ca`); run that role first, as
`playbooks/setup/setup.yml` does.

## Variables

None.
