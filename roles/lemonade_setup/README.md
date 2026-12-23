# lemonade_setup

Install and configure [Lemonade Server][lemonade] (`lemond`) on Ubuntu
hosts. Lemonade provides an OpenAI-compatible HTTP API for running LLMs
locally on CPU, GPU (ROCm/Vulkan), or NPU hardware.

## Architecture

This role manages one systemd service — the package-shipped `lemond.service`
— and a drop-in that injects API keys:

```text
lemond (loopback only, :13305)
   └── systemd drop-in: /etc/systemd/system/lemond.service.d/10-auth.conf
          └── EnvironmentFile: /etc/lemonade/lemonade-auth.env
tailscaled  → reverse-proxy → lemond
   └── `tailscale serve --https=13305 http://127.0.0.1:13305`
Prometheus  → https://<host>.ts.net:13305/metrics  (Bearer auth required)
```

**lemond binds loopback by default.** TLS termination and external exposure
are `tailscale serve`'s responsibility. On a host that cannot use
`tailscale serve`, set `lemonade_setup_host: 0.0.0.0` to serve the LAN
directly; the API is then plain HTTP, protected only by the API keys.

Server settings are applied via `lemonade config set` (written to
`/var/lib/lemonade/config.json`, owned by the `lemonade` user). The role
does not template that file directly to avoid conflicts with lemond's own
upgrade-time rewrites.

Prometheus metrics are served at `/metrics` on the main API port.
No separate exporter process is required or wanted.

## Supported Platforms

- Ubuntu 24.04 (Noble)
- Ubuntu 26.04 (Resolute)
- Ubuntu 26.10 (Stonking) — uses the Resolute PPA suite until native builds are published

## Installation Methods

| Value    | Description                   |
|----------|-------------------------------|
| `deb`    | Install from the official PPA |
| `source` | Clone and build with CMake    |

The default is `deb`.

With the `deb` method, `lemonade_setup_package_state` (default
`"latest"`) upgrades `lemonade-server` to each new PPA release and
restarts lemond. Set it to `"present"` to leave an installed version
alone.

## Role Variables

### General

| Variable                              | Default                                |
|---------------------------------------|----------------------------------------|
| `lemonade_setup_install_method`       | `"deb"`                                |
| `lemonade_setup_host`                 | `"localhost"`                          |
| `lemonade_setup_port`                 | `13305`                                |
| `lemonade_setup_package_port`         | `13305`                                |
| `lemonade_setup_log_level`            | `"info"`                               |
| `lemonade_setup_max_loaded_models`    | `3`                                    |
| `lemonade_setup_ctx_size`             | `65536`                                |
| `lemonade_setup_global_timeout`       | `600`                                  |
| `lemonade_setup_enable_dgpu_gtt`      | `false`                                |
| `lemonade_setup_usage_log_enabled`    | `false`                                |
| `lemonade_setup_rocm_channel`         | `""`                                   |
| `lemonade_setup_broadcast`            | `false`                                |
| `lemonade_setup_inhibit_suspend`      | `true`                                 |
| `lemonade_setup_allowed_origins`      | `[]`                                   |
| `lemonade_setup_llamacpp_backend`     | `"rocm"`                               |
| `lemonade_setup_run_rocm_setup`       | `true`                                 |
| `lemonade_setup_start_service`        | `true`                                 |

`lemonade_setup_global_timeout` bounds HTTP, inference and readiness
checks.  Keep it above the client's timeout: the Hermes client waits 600 s
for these servers, and a server that cuts in first turns a slow generation
into a client error.  snoc-strix runs 900 for that reason; other hosts
inherit lemond's 600 default.

`lemonade_setup_enable_dgpu_gtt` includes GTT in hardware-based model
filtering — relevant on unified-memory hosts where the GPU maps far more
than the VRAM carve-out.  `lemonade_setup_usage_log_enabled` turns on
lemond's local token-usage log (one JSON line per request, daily
rollover, bounded retention).  Both default to lemond's own values.
`lemonade_setup_rocm_channel` (`stable` or `nightly`, lemond >= 2026.52.0)
pins the ROCm build channel; empty leaves lemond's default.

### Authentication

| Variable                           | Default                                          |
|------------------------------------|--------------------------------------------------|
| `lemonade_setup_api_key`           | `"{{ vault_lemonade_setup_api_key }}"`           |
| `lemonade_setup_admin_api_key`     | `"{{ vault_lemonade_setup_admin_api_key }}"`     |

Both keys are written to `/etc/lemonade/lemonade-auth.env` (mode `0600`,
`root:root`) and loaded into lemond via the systemd drop-in.
`LEMONADE_API_KEY` gates all inference and model-management endpoints.
`LEMONADE_ADMIN_API_KEY` additionally covers `/internal/*`.

The package starts lemond before these files exist, so the role writes
them and restarts lemond before any task that talks to the server
(backend installs, `lemonade config set`). A failure later in the role
therefore cannot leave lemond running without API keys.

### Tailscale serve

| Variable                              | Default   |
|---------------------------------------|-----------|
| `lemonade_setup_tailscale_serve`      | `true`    |
| `lemonade_setup_tailscale_https_port` | `13305`   |

Set `lemonade_setup_tailscale_serve: false` for hosts where `tailscale`
runs outside Linux (e.g. `snoc-gaming`, which runs WSL2 under Windows).
On those hosts run the equivalent command manually on Windows:

```powershell
tailscale serve --bg --https=13305 http://127.0.0.1:13305
```

### Allowed origins

lemond validates the `Origin` header of browser requests and answers
`403 {"error": "Origin not allowed"}` before it looks at any API key.
Loopback and same-origin requests pass by default, but a TLS frontend
such as `tailscale serve` presents an external `https://` origin that
must be allowlisted. Clients that send no `Origin` header (curl, the
`lemonade` CLI, server-side SDKs) are not affected.

When `lemonade_setup_tailscale_serve` is true the role appends
`https://<node>.<tailnet>.ts.net:<https_port>` to
`lemonade_setup_allowed_origins` automatically. Hosts where tailscale
runs outside Linux must list the origin themselves:

```yaml
lemonade_setup_allowed_origins:
  - https://snoc-gaming.example.ts.net:13305
```

A non-empty list is authoritative: direct LAN origins that browsers use
must be listed too. Wildcards such as `http://192.168.1.50:*` and
`https://*.example.com` are supported. An empty resulting list leaves
the existing `allowed_origins` setting untouched.

### Source Build

| Variable                        | Default                                          |
|---------------------------------|--------------------------------------------------|
| `lemonade_setup_source_repo`    | `"https://github.com/lemonade-sdk/lemonade.git"` |
| `lemonade_setup_source_version` | `"HEAD"`                                         |
| `lemonade_setup_source_dir`     | `"~/Projects/lemonade"`                          |
| `lemonade_setup_source_force`   | `false`                                          |

### llama.cpp Backend

| Variable                              | Default    |
|---------------------------------------|------------|
| `lemonade_setup_llamacpp_backend`     | `"rocm"`   |
| `lemonade_setup_llamacpp_rocm_args`   | `""`       |
| `lemonade_setup_llamacpp_vulkan_args` | `""`       |
| `lemonade_setup_llamacpp_rocm_bin`    | `"latest"` |

`lemonade_setup_llamacpp_backend` selects which backend lemond uses at
runtime. Valid values: `rocm`, `vulkan`, `cpu`, `metal`.

`lemonade_setup_llamacpp_rocm_args` passes extra flags to `llama-server`
for the ROCm backend. The current fleet-wide value is
`"-fa on -ctk q8_0 -ctv q8_0"`: enables flash attention and quantized KV
cache, cutting VRAM ~15% with negligible throughput impact.

`lemonade_setup_llamacpp_vulkan_args` passes extra flags to `llama-server`
for the Vulkan backend. lemond passes no `-ngl`, so llama.cpp's auto-fit
chooses the GPU layer count; with a large `lemonade_setup_ctx_size` it can
leave layers on the CPU. On one 16 GB GPU, Qwen3-14B Q4_0 at the default
64K context ran at 17.5 tokens/s with the default and 54 tokens/s with
`"-ngl 99"`. The trade-off of `-ngl 99` is that a model larger than VRAM
fails to load instead of spilling to the CPU. An empty value leaves
`llamacpp.vulkan_args` untouched (it does not clear a value set earlier).

When the backend is `vulkan`, or `lemonade_setup_backends` lists a
`:vulkan` backend, the role installs `lemonade_setup_vulkan_packages`
(default `libvulkan1`, `mesa-vulkan-drivers`, `vulkan-tools`). The
`lemonade-server` package depends on neither a Vulkan loader nor a driver,
so a headless host otherwise has none and the backend finds no GPU.
`mesa-vulkan-drivers` covers AMD and Intel; override the list for other
GPUs, or set it to `[]` to install nothing.

`lemonade_setup_llamacpp_rocm_bin` controls which binary build lemond
uses: `"latest"` takes automatic fixes but risks regressions; a pinned
build ID gives reproducibility. Both hosts are currently on `"latest"`.
It is only applied when `lemonade_setup_llamacpp_backend` is `rocm`:
setting `llamacpp.rocm_bin` makes lemond install the ROCm llama.cpp build
and the TheRock runtime (about 13 GB) synchronously, which is wasted on the
`vulkan`, `cpu` and `metal` backends and can exceed the `lemonade config set`
client timeout of 30 s.

When `lemonade_setup_llamacpp_backend == "rocm"` the role runs
`rocm_setup` first unless `lemonade_setup_run_rocm_setup` is `false`.

### loom Backend

| Variable                           | Default |
|------------------------------------|---------|
| `lemonade_setup_loom_args`         | `""`    |
| `lemonade_setup_loom_memory_check` | `true`  |

`lemonade_setup_loom_args` passes extra flags to the loom backend, for
example `"--memory_bytes=83000000000"` for its memory budget. An empty
value leaves `loom.args` untouched.

When the args carry `--memory_bytes`, the role fails if that budget is
larger than the GPU can map. The ceiling is `rocm_setup_gtt_size_gib`
when it is set for the host, otherwise the GTT size the running kernel
reports in `/sys/class/drm/card*/device/mem_info_gtt_total`. A budget
above the ceiling makes the driver return `RESOURCE_EXHAUSTED` and loom
exit mid-stream; on a unified-memory host the fix is usually to raise
`rocm_setup_gtt_size_gib` (see the `rocm_setup` README). Hosts with no
GTT figure, such as WSL, are not checked. Set
`lemonade_setup_loom_memory_check: false` to skip the check.

### Backends

```yaml
lemonade_setup_backends:
  - llamacpp:rocm
  - llamacpp:vulkan
  - llamacpp:cpu   # omit on gfx1201 (gaming) — not supported
```

List of backends to assert are installed, as `lemonade backends install`
names. The role checks `lemonade backends` output before each install and
skips backends already present (`installed` in the output), avoiding the
~1.9 GB re-download on every play.

**The supported set is GPU-specific.** gfx1151 (strix) and gfx1201
(gaming) differ. Always set this in host_vars, not group_vars. An empty
list (the default) means no backend management — lemond uses whatever is
already present, which may silently be Vulkan even when ROCm is intended.

A host can be fully configured, healthy, scraping green, and serving
inference at 1/5th of its hardware's throughput if the right backend is
not installed. `lemonade_setup_backends` is the fix for that failure
mode.

### Lemonade Nexus mesh phase

Lemonade Nexus (`lemonade-sdk/lemonade-nexus`) is a self-hosted userspace
mesh VPN (WireGuard via BoringTun) with cryptographic identity and
attestation-based security. It ships as a GitHub release deb, **not** the
lemonade PPA, so this role installs it from a pinned release asset.

The phase is **off by default**. A host opts in with
`lemonade_setup_nexus_enabled: true`. Nexus runs alongside lemond and is
independent of it until the Nexus-integrated lemond release (upstream
PR #3930) lands.

| Variable | Default | Description |
|----------|---------|-------------|
| `lemonade_setup_nexus_enabled` | `false` | Opt this host into the mesh phase. |
| `lemonade_setup_nexus_version` | `"2026.12.13"` | Pinned release. Update together with the sha256. |
| `lemonade_setup_nexus_deb_sha256` | (per-release) | Digest of the pinned deb; must be updated with the version. |
| `lemonade_setup_nexus_mode` | `"genesis"` | `genesis` bootstraps a new network; `join` onboards to an existing genesis server. |
| `lemonade_setup_nexus_genesis_fqdn` | `""` | Certificate FQDN of the genesis server; required for `join`. |
| `lemonade_setup_nexus_onboard_token` | `""` | Single-use enrollment token for immediate admission on join. Empty skips onboarding (it would otherwise block up to 900 s waiting for admin approval). |
| `lemonade_setup_nexus_root_pubkey` | vault | Trust anchor for join mode. |
| `lemonade_setup_nexus_genesis_pubkey` | vault | Trust anchor for join mode. |

**Blockers to be clear-eyed about** (upstream status DEFERRED; see
`~/Projects/nexus-fleet/README.md`):

1. **Epoch 1 quorum needs five qualifying founders.** Three physical nodes
   can't form a quorum alone — extra server instances (VMs/containers) or a
   relaxed rule are needed.
2. **Tier 1 attestation requires AMD SEV-SNP + COCONUT-SVSM vTPM.** Strix
   Halo / gfx1201 client APUs will run the mesh but almost certainly won't
   reach Tier 1.
3. **ACME/DNS prerequisite.** The API listeners are withheld until a usable
   Let's Encrypt certificate exists (no plaintext fallback), and the SEIP
   FQDN must resolve publicly. Verify this before enabling on a
   Tailscale-only homelab.
4. **PR #3930** (lemond joins a mesh as an inference device) hasn't landed
   in a stable lemonade-server release.

The join flow is only partially automated: onboarding runs only when
`lemonade_setup_nexus_onboard_token` is set (token admission). Without a
token the config is written and the services started, and onboarding is
left to the operator. The join config schema (`lemonade-nexus.json.j2`)
should be verified against the installed nexus version before use.

## Vault variables required

Add to `playbooks/secrets.yml`:

```yaml
vault_lemonade_setup_api_key: <key>
vault_lemonade_setup_admin_api_key: <key>
# Only for the Lemonade Nexus mesh phase (join mode):
vault_lemonade_nexus_root_pubkey: <hex Ed25519>
vault_lemonade_nexus_genesis_pubkey: <base64 Ed25519>
```

Both must share the value used in the Prometheus scrape config
(`/etc/prometheus/secrets/lemonade-api-key` in batesste-homesetup).

## Example Playbook

```yaml
- hosts: lemonade_servers
  roles:
    - role: sbates130272.batesste.lemonade_setup
      vars:
        lemonade_setup_llamacpp_backend: rocm
        lemonade_setup_run_rocm_setup: false
```

## Verification

```bash
# Auth and reachability (on the host via SSH)
systemctl is-active lemond
curl -s -o /dev/null -w '%{http_code}\n' localhost:13305/metrics
# expect 401 (key enforced)

# From anywhere on the tailnet
curl -s -o /dev/null -w '%{http_code}\n' \
  -H "Authorization: Bearer $LEMONADE_API_KEY" \
  https://<host>.fold-leaffish.ts.net:13305/metrics
# expect 200 (unauthenticated should still be 401)

# Backends actually installed (run on the host as the lemonade user)
lemonade backends | grep -E 'llamacpp +(rocm|vulkan|cpu)'
# each line expected to contain "installed"

# Active backend matches config
lemonade config 2>/dev/null | grep backend

# Smoke test with a throughput number (run on demand, takes ~2 min)
lemonade bench Qwen3.5-4B-MTP-GGUF --scenarios chat --runs 1
# healthy: >100 tok/s on strix (rocm), >150 tok/s on gaming (rocm)
# if you see ~29 tok/s the backend fell back to vulkan — recheck backends
```

## Dependencies

When `lemonade_setup_llamacpp_backend == "rocm"` (the default) and
`lemonade_setup_run_rocm_setup == true`, the role automatically includes
`sbates130272.batesste.rocm_setup`.

## License

Apache-2.0

<!-- References -->

[lemonade]: https://github.com/lemonade-sdk/lemonade
