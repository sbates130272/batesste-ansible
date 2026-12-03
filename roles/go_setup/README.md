# go_setup

Install Go from the official [go.dev](https://go.dev/dl/) tarball into `/usr/local/go` and add it to PATH via `/etc/profile.d/go.sh`.

[Galaxy](https://galaxy.ansible.com/ui/repo/published/sbates130272/batesste/content/role/go_setup/)

## Features

- Queries go.dev for the latest stable release by default; pin with `go_setup_version`
- Removes stale Ubuntu Go apt packages (`golang`, `golang-go`, `gccgo-go`) that shadow the tarball install
- Writes `/etc/profile.d/go.sh` to put `/usr/local/go/bin` on PATH for all users
- Idempotent: skips the download when the installed version already matches

## Requirements

None beyond a supported Ubuntu host.

## Role Variables

```yaml
# Leave empty to install the latest stable Go release from go.dev.
go_setup_version: ""

# Where Go is unpacked (go.dev convention).
go_setup_install_dir: /usr/local/go

# Remove stale Go apt packages that conflict with the tarball install.
go_setup_remove_apt_golang: true

# Optional GitHub API token (not required for go.dev; kept for consistency).
go_setup_github_api_token: "{{ lookup('env', 'GITHUB_TOKEN') | default('') }}"
```

## Example Playbook

```yaml
- hosts: all
  roles:
    - role: sbates130272.batesste.go_setup
```

## Version Management

The role queries `https://go.dev/dl/?mode=json` for the latest stable release when `go_setup_version` is empty. Set `go_setup_version: "1.24.3"` to pin a specific version across the fleet.
