# AMD ROCm Setup

An Ansible role to install and setup a complete [AMD ROCm][ref-rocm]
environment compatible with AMD [Radeon][ref-radeon] and
[Instinct][ref-instinct] accelerators.

## Overview

This role installs ROCm using [these instructions][ref-install] as a
guide. Note that it is targeted at pure Linux but can also be used to
install on [WSL-based systems][ref-wsl]. Pure Windows installs are not
currently supported.

## Requirements

# Role Variables

Available variables are listed below, along with default values (see
[defaults/main.yml](./defaults/main.yml)):

```yaml
# ROCm version to install (use 'latest' for automatic detection)
rocm_setup_rocm_version: latest
rocm_setup_amdgpu_version: latest

# Single file for ROCm APT sources (deb822 format)
rocm_setup_sources_file: /etc/apt/sources.list.d/rocm.sources

# Cache validity window (seconds) for apt tasks that run after a
# guaranteed-fresh refresh earlier in the same play
rocm_setup_apt_cache_valid_time: 600

# User to configure for ROCm access (adds to render group)
rocm_setup_user: rocm_user

# Reboot timeout in seconds
rocm_setup_reboot_timeout: 300

# Skip reboot steps (useful for CI, containers, or manual control)
rocm_setup_skip_reboot: true

# WSL install mode: false (Linux), legacy (roc4wsl), or rocdxg (librocdxg)
rocm_setup_wsl: false

# Deprecated: true maps to legacy when rocm_setup_wsl is false
rocm_setup_wsl_install: false

# ROCDXG settings (when rocm_setup_wsl: rocdxg)
rocm_setup_wsl_librocdxg_repo: https://github.com/ROCm/librocdxg.git
rocm_setup_wsl_librocdxg_version: develop
rocm_setup_wsl_win_sdk_path: ""
rocm_setup_wsl_install_win_sdk: true
rocm_setup_wsl_win_sdk_winget_id: Microsoft.WindowsSDK.10.0.26100
rocm_setup_wsl_hsa_enable_dxg_detection: true
rocm_setup_wsl_hsa_override_gfx_version: ""
rocm_setup_wsl_librocdxg_force: false
rocm_setup_wsl_run_hip_check: true

# Run ROCm checks (rocminfo and HIP compilation)
# Set to false in CI or when no AMD GPUs are present
rocm_setup_run_checks: true

# AMD Device Metrics Exporter for Prometheus
rocm_setup_install_metrics_exporter: true
rocm_setup_metrics_exporter_version: latest
rocm_setup_metrics_exporter_repo_uri: https://repo.radeon.com/device-metrics-exporter/apt/VERSION
rocm_setup_metrics_exporter_port: 5000
rocm_setup_metrics_exporter_config_path: /etc/metrics/config.json
rocm_setup_metrics_exporter_open_firewall: true

# xrocmtop: btop-style terminal UI for AMD ROCm and Vulkan GPU monitoring
rocm_setup_install_xrocmtop: false
rocm_setup_xrocmtop_version: latest
rocm_setup_xrocmtop_install_dir: /usr/local/bin

# ROCm-CLI: local AI on AMD GPUs — one binary, zero setup
rocm_setup_install_rocm_cli: false
rocm_setup_rocm_cli_channel: release

# Extra kernel packages installed before amdgpu-dkms
rocm_setup_extra_kernel_packages: []
```

Set `rocm_setup_extra_kernel_packages` from inventory when a target host needs
kernel-specific packages before `amdgpu-dkms`, such as `linux-modules-extra-aws`
on EC2.

## WSL support

Set `rocm_setup_wsl` to choose how ROCm is installed on
[WSL-based systems][ref-wsl]:

| Value | Description |
| ----- | ----------- |
| `false` | Standard Linux install (default) |
| `legacy` | Legacy roc4wsl packages (`hsa-runtime-rocr4wsl-amdgpu`) |
| `rocdxg` | ROCDXG path: standard ROCm apt packages plus [librocdxg][ref-librocdxg] |

For new WSL hosts, prefer `rocm_setup_wsl: rocdxg`. This follows AMD's
[ROCDXG WSL guide][ref-wsl-rocdxg]: install Adrenalin 26.2.2+ on Windows,
then let the role install the Windows SDK (via winget), build librocdxg, and
configure `HSA_ENABLE_DXG_DETECTION` (for ROCm releases before 7.13).

### Windows SDK (ROCDXG only)

[librocdxg][ref-librocdxg] needs Windows SDK **headers** on the Windows host
(not a Linux package). The role can install them from WSL by calling
`powershell.exe winget install` when `rocm_setup_wsl_install_win_sdk` is
`true` (default).

**Manual install** (elevated PowerShell on Windows):

```powershell
winget install Microsoft.WindowsSDK.10.0.26100 `
  --accept-package-agreements --accept-source-agreements
```

Or download the installer from the [Windows SDK page][ref-win-sdk].

**From WSL** (same command, works if winget is on PATH in PowerShell):

```bash
powershell.exe -Command "winget install Microsoft.WindowsSDK.10.0.26100 --accept-package-agreements --accept-source-agreements"
```

winget usually needs an **elevated** Windows session. If the role's automatic
install fails (common over SSH with no UAC prompt), run the command once in
"Run as administrator" PowerShell on Windows, then re-run Ansible.

Override the winget package id or disable auto-install:

```yaml
rocm_setup_wsl_install_win_sdk: true
rocm_setup_wsl_win_sdk_winget_id: Microsoft.WindowsSDK.10.0.26100
# Or pin the detected Include path after manual install:
# rocm_setup_wsl_win_sdk_path: >-
#   /mnt/c/Program Files (x86)/Windows Kits/10/Include/10.0.26100.0
```

`rocm_setup_wsl_install: true` remains supported but is deprecated; it maps to
`legacy` when `rocm_setup_wsl` is unset.

Example inventory for a WSL laptop with HIP workloads:

```yaml
amd-laptop:
  ansible_host: 10.0.0.107
  ansible_user: stebates
  rocm_setup_wsl: rocdxg
  rocm_setup_install_metrics_exporter: false
  # Optional for some APUs (e.g. Strix Halo):
  # rocm_setup_wsl_hsa_override_gfx_version: "11.0.0"
```

ROCDXG installs are not exercised in CI (no `/dev/dxg` or Windows SDK on
runners). Validate manually with `rocminfo` and `hipcc` on the WSL host.

The role installs `~/.config/rocm/wsl-env.sh` and sources it from both
`~/.bashrc` and `~/.profile` for the configured `rocm_setup_user`, so new
interactive and login shells pick up `PATH`, `LD_LIBRARY_PATH`, and
`HSA_ENABLE_DXG_DETECTION` without manual `source`.

When `rocm_setup_run_checks` is true (default), the role runs `rocminfo` after
ROCDXG setup. On `rocdxg` hosts, set `rocm_setup_wsl_run_hip_check: true`
(default) to also compile and run the bundled HIP hello-world test using the
same `wsl-env.sh` path as interactive shells. Set it to `false` to skip the
HIP compile/run step (for example on hosts without a usable GPU at playbook
time).

On bare metal the GPU checks are skipped, with a warning, when every AMD GPU
is bound to `vfio-pci` or `pci-stub` because it is passed through to a VM. A
GPU with no driver bound still fails the checks.

## GPU memory (GTT) limit on unified-memory hosts

On a unified-memory host such as Strix Halo the integrated GPU maps
system RAM, and the kernel's TTM page limit caps that at half of RAM by
default. A 128 GB machine then gives the GPU about 61 GiB whatever the
BIOS carve-out says, and a workload budgeted above that fails with
`RESOURCE_EXHAUSTED`.

| Variable | Default | Description |
|----------|---------|-------------|
| `rocm_setup_gtt_size_gib` | undefined | GTT limit in GiB. Unset leaves the host alone; set it in `host_vars` for unified-memory hosts only |
| `rocm_setup_gtt_allow_above_90_percent` | `false` | Allow a size above 90% of RAM (120 GiB on a 128 GB Strix Halo is about 98% of what Linux sees) |

When set, the role writes `/etc/default/grub.d/60-amd-gtt.cfg`, which
adds `amdttm.pages_limit`, `amdttm.page_pool_size`, `ttm.pages_limit`
and `ttm.page_pool_size` to the kernel command line, and runs
`update-grub`. `amdttm` is what `amdgpu-dkms` uses and `ttm` is the
in-tree equivalent; both are set so a driver change does not silently
halve the limit. The value is in 4 KiB pages: GiB x 262144.

The role never reboots for this. The limit applies from the next boot,
and until then each run prints a warning with the live and target
`pages_limit`. The variable is ignored on WSL, and the role fails on a
non-WSL host with no `/etc/default/grub`. Unsetting the variable later
does not remove the drop-in; delete it and run `update-grub` by hand.

Verify after the reboot:

```bash
cat /sys/module/amdttm/parameters/pages_limit   # GiB x 262144
sudo dmesg | grep 'GTT memory ready'            # about 122880M for 120 GiB
cat /sys/class/drm/card0/device/mem_info_gtt_total
```

## Version Management

The `rocm_setup_rocm_version`, `rocm_setup_amdgpu_version`, and
`rocm_setup_metrics_exporter_version` variables can be set to:
- `latest` - Uses the [rocm-latest](./files/rocm-latest) script to
  automatically detect the latest version (use `ONLY_ONE=ROCM`,
  `ONLY_ONE=AMDGPU`, or `ONLY_ONE=METRICS_EXPORTER` to query one
  component only)
- Specific version (e.g., `6.3.0` or `1.4.2`) - Installs that exact
  version.

`rocm_setup_package_state` (default `latest`) controls whether an
existing install is upgraded. With `latest`, each run moves the
unversioned `amdrocm` meta-package to the newest release the repo
publishes (for example 10.1 to 10.2) and picks up patch revisions of
versioned packages. Set it to `present` to leave an installed version
alone.

## Replacing ROCm Versions

Installing a new ROCm version replaces the existing installation. This
is the standard behavior for most systems.

## AMD Device Metrics Exporter

This role can optionally install and configure the [AMD Device Metrics
Exporter](https://github.com/ROCm/device-metrics-exporter), which
exposes AMD GPU and CPU metrics in Prometheus format. The exporter
runs as a systemd service and listens on port 2021 by default. When
`rocm_setup_metrics_exporter_version` is `latest`, the role uses the
[rocm-latest](./files/rocm-latest) script to detect the latest
release (same as for ROCm and amdgpu).

Features:
- Automatic build from source (latest release or specific version)
- Systemd service configuration with automatic restart
- Health checks to verify the exporter is responding
- Configurable port and installation path
- Automatic installation of Go compiler if needed

To enable:
```yaml
rocm_setup_install_metrics_exporter: true
```

To disable (useful in CI or on systems without AMD hardware):
```yaml
rocm_setup_install_metrics_exporter: false
```

### Network Access for VMs

By default, the exporter binds to `0.0.0.0` (all interfaces), making it
accessible from other machines on the LAN. This is particularly useful when:
- The target host is a VM and you want to scrape metrics from the host machine
- You have a centralized Prometheus server monitoring multiple systems
- You want to access metrics from Grafana running on a different machine

The role automatically:
- Configures the exporter to listen on all network interfaces
- Opens the firewall port (2021) if UFW is enabled
- Displays the LAN-accessible URL after installation

To restrict to localhost only:
```yaml
rocm_setup_metrics_exporter_bind_address: 127.0.0.1
rocm_setup_metrics_exporter_open_firewall: false
```

**Important Note for VMs and Systems Without GPUs:**

The AMD Device Metrics Exporter handles missing hardware gracefully:

**Behavior:**
- **With AMD GPUs detected**: Exports full GPU metrics (power, temperature,
  utilization, etc.)
- **Without GPUs (VM without passthrough)**: Exporter still runs and responds
  to `/metrics` requests
  - Version 1.3.1+: Omits unsupported/unavailable fields
  - Older versions: Reports unavailable metrics as `0`
  - Logs indicate which fields are unsupported

**Hardware Access:**
- Requires `/dev/kfd` and `/dev/dri` device access for full functionality
- In VMs with GPU passthrough, these devices should be available
- Without passthrough, the exporter runs but reports minimal/no GPU data

**Troubleshooting:**
- Check service status: `systemctl status device-metrics-exporter`
- View logs: `journalctl -u device-metrics-exporter -n 50`
- Verify devices: `ls -la /dev/kfd /dev/dri/`
- Test metrics: `curl http://localhost:2021/metrics`

# Dependencies

This role depends on the `check_platform` role for platform compatibility
verification.

# Example Playbook

## Standard Installation (Replace existing ROCm)

```yaml
---
- name: Install ROCm on AMD systems
  hosts: amd_hosts
  roles:
    - role: rocm_setup
      vars:
        rocm_setup_rocm_version: "6.3.0"
        rocm_setup_user: myuser
```

## VM Setup with LAN-Accessible Metrics

```yaml
---
- name: Install ROCm on VM with metrics accessible from host machine
  hosts: amd_vm
  roles:
    - role: rocm_setup
      vars:
        rocm_setup_rocm_version: "6.3.0"
        rocm_setup_user: myuser
        # Enable metrics exporter with LAN access (default)
        rocm_setup_install_metrics_exporter: true
        rocm_setup_metrics_exporter_bind_address: 0.0.0.0
        rocm_setup_metrics_exporter_open_firewall: true
```

After installation, you can access metrics from the host machine or any LAN
device:
```bash
# From host machine (replace VM_IP with your VM's IP address)
curl http://VM_IP:2021/metrics

# Example output (when AMD hardware is detected):
# amd_num_gpus 1
# amd_gpu_power_avg{gpu="0"} 150.5
# amd_gpu_current_temperature{gpu="0"} 65.0
```

**Note:** The exporter gracefully handles systems without GPUs:
```bash
# Check if exporter is running and responding
curl http://VM_IP:2021/metrics

# View detailed logs to see what hardware was detected
journalctl -u device-metrics-exporter -n 50

# Example: System without GPUs will show minimal metrics
# The /metrics endpoint will still respond, just with limited data
```

If you prefer not to install the exporter on systems without AMD hardware:
```yaml
rocm_setup_install_metrics_exporter: false
```

## ROCm version metrics (node-exporter textfile collector)

The role installs `/usr/local/bin/rocm-version.sh` with an hourly
`rocm-version.timer`. It writes `rocm-version.prom` into the directory
node-exporter reads textfiles from, and the role refreshes it at the
end of every run so an upgrade shows up immediately.

| Series | Meaning |
| --- | --- |
| `rocm_version_present` | `1` when a ROCm stack was found, else `0` |
| `rocm_version_info{version}` | ROCm release, e.g. `10.2.0` |
| `rocm_hip_version_info{hip_version}` | HIP runtime version from `hipconfig --version` |
| `rocm_version_prefix_mismatch{version}` | `/opt/rocm` resolves to a different release than `PATH` |
| `amdgpu_dkms_present` | `1` when an amdgpu DKMS module is built for the running kernel |
| `amdgpu_dkms_kernel_mismatch` | amdgpu is built by DKMS, but not for the running kernel |
| `amdgpu_dkms_version_info{dkms_version}` | amdgpu driver release, e.g. `31.70.0.0` |
| `amdgpu_dkms_package_info{package_version}` | `amdgpu-dkms` version as dpkg records it |
| `amdgpu_dkms_module_info{module_version}` | DKMS tree version built for the running kernel |

The collector finds ROCm through `hipconfig` on `PATH`, then
`/opt/rocm/bin`, then the newest `/opt/rocm/core-<ver>` prefix. The
last case covers a therock prefix that has no `/opt/rocm/bin` or
`/opt/rocm/core` alternatives links.

On the full install those links come from the `amdrocm-core`
metapackage. A minimal therock install (`rocm_setup_minimal: true`)
skips that package, so the role registers the same alternatives itself:
`/opt/rocm/{bin,lib,include,llvm,amdgcn,libexec,share}`, `/opt/rocm/core`,
`/opt/rocm/core-<major>`, and `/usr/bin` links for `hipcc`, `hipconfig`,
`amdclang` and the other tools present in the prefix. A path that already
exists and is not an alternatives link is left alone.
`/etc/profile.d/rocm.sh` exports
`ROCM_PATH`, `PATH` and `LD_LIBRARY_PATH` for the versioned prefix.

| Variable | Default | Description |
| --- | --- | --- |
| `rocm_setup_install_version_collector` | `true` | Install the collector and its timer |
| `rocm_setup_version_collector_textfile_dir` | `""` | Output directory; empty detects the one node-exporter reads |

It is skipped on hosts without `prometheus-node-exporter` (installed
by the `fave_packages` role), and the role does not change
node-exporter's own configuration.

## xrocmtop

This role can optionally install [xrocmtop](https://github.com/argakiig/xrocmtop),
a `btop`-style terminal UI for monitoring AMD ROCm and Vulkan GPUs from the
CLI. It provides live gauges, scrolling history graphs, a per-process GPU
table, a Vulkan device panel, and an SMU metrics panel. It is particularly
useful for APU systems with unified memory.

The binary is downloaded from the project's GitHub releases page (prebuilt
glibc build; no Rust toolchain required on the target host).

> **Note:** `xrocmtop` relies on the `amdgpu` kernel driver and will **not**
> work on WSL2-based Linux environments, where that driver is unavailable.

It is not installed by default. To install:
```yaml
rocm_setup_install_xrocmtop: true
```

To pin a specific version instead of always pulling the latest:
```yaml
rocm_setup_xrocmtop_version: "0.2.0"
```

## ROCm-CLI

This role can optionally install [ROCm-CLI](https://github.com/ROCm/rocm-cli),
a command-line tool for setting up and running local AI on AMD GPUs. It ships
as a single prebuilt binary (`rocm` and `rocmd`) with a full-screen TUI
dashboard for GPU telemetry, model serving, and chat.

The installer fetches a prebuilt bundle from GitHub releases, verifies its
SHA-256 checksum and signature, and installs the binaries into `~/.local/bin`
for the configured `rocm_setup_user`. The role installs `curl`, `openssl` and
`tar`, which the installer needs.

The role does not edit the user's shell profile. Make sure `~/.local/bin` is
on `PATH` (the stock Ubuntu `~/.profile` adds it when the directory exists).

It is not installed by default. To install the latest stable release:
```yaml
rocm_setup_install_rocm_cli: true
```

`rocm_setup_rocm_cli_channel` selects what is installed:

| Value | Installs |
| --- | --- |
| `release` (default) | the latest stable release |
| `nightly` | the rolling nightly prerelease |
| a tag such as `v0.3.0` | that release, pinned |

The installer always reinstalls, so the task re-downloads the bundle on every
run. It reports a change only when the installed binaries differ afterwards.

The role installs only the CLI. It never runs `rocm install sdk`, which
installs a separate, per-user ROCm runtime managed by the CLI (the newest
stable ROCm by default since v0.3.0). That runtime is independent of the
system ROCm this role installs under `/opt/rocm`. Use
`rocm install sdk --version <x>` to pin it.

# Testing

Run the following from the folder this README resides in.
```
ANSIBLE_ROLES_PATH=../ ansible-playbook -i <host_file> ./tests/test.yml
```
There is an [example hosts file](../../inventory/inventories/hosts-rocm-setup.yml) that users can
use as a template for their testing.

# Author and License Information

See the [meta file](./meta/main.yml) for more information on the
author, licensing and other details.

[ref-rocm]: https://www.amd.com/en/products/software/rocm.html
[ref-radeon]: https://www.amd.com/en/products/graphics/desktops/radeon.html
[ref-instinct]: https://www.amd.com/en/products/accelerators/instinct.html
[ref-install]: https://rocm.docs.amd.com/projects/install-on-linux/en/latest/index.html
[ref-wsl]: https://learn.microsoft.com/en-us/windows/wsl/install
[ref-wsl-rocdxg]: https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/install/installryz/wsl/howto_wsl.html
[ref-librocdxg]: https://github.com/ROCm/librocdxg
[ref-win-sdk]: https://developer.microsoft.com/windows/downloads/windows-sdk/
