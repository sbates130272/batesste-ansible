# homesetup_deploy

Run the `batesste-homesetup` deploy scripts on a node, one at a time, so the node matches `main` of that repo.

[Galaxy](https://galaxy.ansible.com/ui/repo/published/sbates130272/batesste/content/role/homesetup_deploy/)

## Features

- Skips the whole pass, changing nothing, unless the existing checkout is on `main`, clean, fast-forwards, and both git-crypt stores (repo and `~/.secrets.env`) are unlocked
- Dry-run pass over every script first (output is kept in the log), then an apply pass
- Strictly sequential: the node has little RAM and systemd-oomd kills services under pressure
- A failed script is not retried; independent scripts carry on, and the run fails at its very end (`tasks_from: report.yml`, last play of the maintain playbook) with the list
- `dograh` is skipped when `hermes` fails or is skipped; both are skipped when a voice call is in flight
- Runs `service_health.sh` and `verify-tailscale-access.sh` after the apply pass, even when a script failed
- Never passes `--vacuum`, `--rotate-credentials`, `--force-download` or `--no-restart`, and never `--pull` to dograh

## Requirements

- Must run as the checkout's owner without become (set `ansible_become: false` in the play vars, since the group var overrides `become:`)
- Lingering enabled for that user so `systemctl --user` works
- Passwordless sudo, which the scripts use themselves

A non-zero exit from `hermes` may mean the model server on another machine did not answer rather than drift.

## Role Variables

```yaml
# Disabled by default; see defaults/main.yml for why.
homesetup_deploy_enable: false
# false: dry-run pass only, report what differs.
homesetup_deploy_apply: true
homesetup_deploy_dir: /home/batesste/Projects/batesste-homesetup
homesetup_deploy_uid: 1000
homesetup_deploy_voice_healthz: http://172.17.0.1:8790/healthz
# Only when the image tag in home-assistant.dc.yml changed.
homesetup_deploy_home_assistant_pull: false
# Ordered script list and post-pass health checks: see defaults/main.yml.
```

## Example Playbook

```yaml
- hosts: snoc-beelink
  gather_facts: false
  vars:
    ansible_become: false
  roles:
    - role: sbates130272.batesste.homesetup_deploy
      vars:
        homesetup_deploy_enable: true
```
