# user_setup Ansible Role

## Overview

This [Ansible][ansible] role adds a new user (defined in
[defaults][defaultsfile]) to the target system(s) and also sets them up as a
passwordless sudo-er. It also copies over their SSH public-key to
allow for remote login *and* copies their SSH private key to allow
access to things like [GitHub][github].

## Features

- Creates user account with passwordless sudo access
- Configures SSH keys for authentication
- Sets up timezone configuration
- Configures emacs editor
- Removes and blocks snap **by default** (see [Snap Removal](#snap-removal))
- Optionally displays driver overrides in Message of the Day (MOTD)

## Role Variables

Available variables are listed below, along with default values (see `defaults/main.yml`):

```yaml
# Username to create
username: batesste

# System timezone
user_setup_timezone: America/Edmonton

# Enable VM shared filesystem mounting
user_setup_vm_fstab: false

# Enable MOTD showing driver overrides (Ubuntu 24.04+)
user_setup_motd: false

# Remove snapd, mask its units and delete all snap data
user_setup_disable_snap: true

# SSH key filename stem (e.g. id_rsa, id_ed25519)
user_setup_ssh_key_name: id_rsa

# Controller-side directory containing the SSH keys
user_setup_ssh_key_src_dir: "{{ lookup('env', 'HOME') }}/.ssh"
```

### Dotfiles Integration

```yaml
# Clone batesste-dotfiles and stow selected packages (default: true)
user_setup_dotfiles_enable: true

# Git URL of the dotfiles repository
user_setup_dotfiles_repo: "https://github.com/sbates130272/batesste-dotfiles.git"

# Local clone destination on the target host
user_setup_dotfiles_dest: "{{ user_setup_home }}/.batesste-dotfiles"

# Earlier versions cloned here; moved to the path above if that does not exist
user_setup_dotfiles_legacy_dest: "{{ user_setup_home }}/.dotfiles"

# Space-separated list of stow packages to install via install.sh
user_setup_dotfiles_packages: "bash git gh"
```

When `user_setup_dotfiles_enable` is `true`:

- `~/.batesste-dotfiles` is cloned and kept up to date
- GNU `stow` is installed and `install.sh` is run for the configured packages
- The `DEBIAN_FRONTEND` blockinfile is skipped (the stowed `.bashrc` already exports it)

Pair with `git_setup_dotfiles_enable: true` so that git role tasks do not
overwrite the stowed `.gitconfig`.

### HuggingFace Token

```yaml
# HuggingFace read token (store in vault; empty = skip)
user_setup_hf_token: ""

# Destination path on the target host (mode 0600)
user_setup_hf_token_path: "{{ user_setup_home }}/.batesste-hugging-face-read-march-2026.token"
```

The token is written with `no_log: true` and is never stored on disk
unencrypted. Store `vault_hf_token` in Ansible Vault and reference it:

```yaml
user_setup_hf_token: "{{ vault_hf_token | default('') }}"
```

### Snap Removal

> **Warning:** this is enabled by default and deletes data. Any snaps
> installed on the host, and their system-wide data, are lost.

When `user_setup_disable_snap` is `true` (the default), the role will:

- Remove the `snapd` package
- Mask the `snapd`, `snapd.socket` and `snapd.seeded` systemd units, so that
  installing `snapd` again later does not reactivate it
- Delete `/snap`, `/var/snap` and `/var/lib/snapd`

On hosts that need snap, opt out **before** the first run of the role:

```yaml
user_setup_disable_snap: false
```

Setting it to `false` afterwards does not undo the removal. To get snap back,
unmask the units and reinstall the package by hand; the deleted data cannot be
recovered:

```bash
sudo systemctl unmask snapd snapd.socket snapd.seeded
sudo apt install snapd
```

These tasks are skipped when `user_setup_unprivileged` is `true`.

### Driver Overrides MOTD

When `user_setup_motd` is set to `true`, the role will:
- Install `driverctl` utility
- Deploy a script to `/etc/update-motd.d/` that displays all driver overrides
- Show PCI device addresses, device names (from lspci), and assigned drivers

This is useful for systems where specific drivers have been manually
bound to devices using `driverctl`.

Example output:
```
==========================================
Driver Overrides (driverctl)
==========================================
Device:  0000:01:00.0
  Name:    NVIDIA Corporation GA102 [GeForce RTX 3080]
  Driver:  vfio-pci

Device:  0000:02:00.0
  Name:    Mellanox Technologies MT27800 ConnectX-5
  Driver:  mlx5_core

==========================================
```

## Usage

By default the role reads SSH keys from `$HOME/.ssh/id_rsa`
(and `.pub`) on the Ansible controller. Override the variables
`user_setup_ssh_key_name` and `user_setup_ssh_key_src_dir` to
use a different key or source directory. For example, to use an
Ed25519 key stored in a custom location:

```yaml
user_setup_ssh_key_name: id_ed25519
user_setup_ssh_key_src_dir: /opt/keys
```

## Example Playbook

```yaml
---
- name: Setup user with driver overrides MOTD
  hosts: servers
  roles:
    - role: user_setup
      vars:
        username: myuser
        user_setup_motd: true
```

[ansible]: https://www.ansible.com/
[defaultsfile]: ./defaults/main.yml
[github]: https://github.com/
