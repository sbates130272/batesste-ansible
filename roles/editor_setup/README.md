# editor_setup

Point `EDITOR` and `VISUAL` at emacs for every user on the host, via `/etc/profile.d/editor.sh`.

[Galaxy](https://galaxy.ansible.com/ui/repo/published/sbates130272/batesste/content/role/editor_setup/)

## Features

- Writes `/etc/profile.d/editor.sh` setting both `EDITOR` and `VISUAL` — git and friends check `VISUAL` first, so setting only `EDITOR` would leave a stray `VISUAL=vi` in control
- Warns when the editor binary is not installed instead of failing the play
- Never touches `~/.bashrc` or `~/.profile`: hosts use stow-managed dotfiles, and system-wide environment belongs in `/etc/profile.d` (see AGENTS.md)

## Requirements

None beyond a supported Ubuntu host. `fave_packages` ships `emacs-nox` on the homelan hosts.

## Role Variables

```yaml
# The editor EDITOR and VISUAL are set to.
editor_setup_editor: emacs
```

## Example Playbook

```yaml
- hosts: all
  roles:
    - role: sbates130272.batesste.editor_setup
```
