# Lemonade Nexus integration — plan note

Status: planning. **snoc-strix chosen as the mesh entrance (genesis node).**
Author: Hermes draft — Stephen to take from here.

## Goal

Connect the homelab lemonade servers into one mesh using **Lemonade Nexus**
(`lemonade-sdk/lemonade-nexus`): a self-hosted userspace mesh VPN (WireGuard
via BoringTun) with cryptographic identity and attestation-based security.

## Decision

- **snoc-strix = genesis node** (mesh entrance). Always-on, already hosts the
  container registry. Bootstraps with `nexus-bootstrap --install-dns-nat`.
- **snoc-gaming / snoc-think = joining nodes**, via
  `nexus-bootstrap --onboard-server <snoc-strix-cert-fqdn>`.
  Caveat: both are currently offline (see `~/Projects/nexus-fleet/README.md`).

## What Nexus is (don't confuse it with `lemonade_setup`)

- Separate **deb from GitHub releases, NOT the lemonade PPA**
  (e.g. `lemonade-nexus_<ver>-1_amd64.deb`).
- Two units: `lemonade-nexus.service` + `nexus-attestd.service`.
- Config: `/var/lib/lemonade-nexus/lemonade-nexus.json` (`root_pubkey`,
  `genesis_pubkey` — secrets, keep in vault). Env:
  `/etc/lemonade-nexus/lemonade-nexus.env` (only `SP_LOG_LEVEL` accepted).
- Ports: `9100/tcp` (public API), `51940/udp` (mesh), `9102/udp` (gossip),
  `3478/udp` (STUN), `9103/udp` (relay), `9101/tcp` (private API), `5335` (DNS).

## Blockers to be clear-eyed about (from nexus-fleet/README.md, status DEFERRED)

1. **Epoch 1 quorum needs five qualifying founders.** Three physical nodes
   can't form a quorum alone — need extra server instances (VMs/containers)
   or the project relaxing the rule.
2. **Tier 1 attestation requires AMD SEV-SNP + COCONUT-SVSM vTPM.** Strix Halo
   (gfx1151) / gfx1201 are client APUs — nodes will run the mesh but almost
   certainly won't reach Tier 1.
3. **PR #3930** (lemond joins a mesh as an inference device) hasn't landed in
   a stable lemonade-server release.

## Proposed ansible changes

### New role: `roles/lemonade_nexus/`

- `defaults/main.yml`: `lemonade_nexus_version`, `lemonade_nexus_release_url`,
  `lemonade_nexus_mode` (`genesis`|`join`), `lemonade_nexus_genesis_fqdn`.
- `tasks/install-deb.yml`: download the pinned deb from GitHub releases,
  `apt install ./…deb` (no apt repo).
- `tasks/genesis.yml`: `nexus-bootstrap --install-dns-nat`.
- `tasks/join.yml`: `nexus-bootstrap --onboard-server {{ genesis_fqdn }}`.
- `templates/lemonade-nexus.json.j2`: `root_pubkey`/`genesis_pubkey` from vault.
- `handlers/main.yml`: restart `lemonade-nexus` / `nexus-attestd`.
- Firewall: open the ports listed above.

### Inventory

- New group `lemonade_nexus` (or per-host vars): `mode` + genesis FQDN.
- snoc-strix: `mode=genesis`; snoc-gaming / snoc-think: `mode=join`.

### Maintain hook

Add to `playbooks/maintain/homelan-maintain.yml`, mirroring the lemonade play:

```yaml
- name: Update lemonade nexus
  hosts: lemonade_nexus
  gather_facts: true
  roles:
    - role: lemonade_nexus
```

## Git state to resolve first

- Local `main` is **behind `origin/main`** (restructure: inventory moved to
  `inventory/`, maintain playbooks only exist on the remote). Fast-forward is
  clean at the commit level (HEAD is an ancestor).
- **Uncommitted edit to `playbooks/hosts.yml`** adds `snoc-think-vm`
  (`10.0.0.131`, ssh port `2222`, rdma/nvme/rocm flags). origin/main *deletes*
  that file, so it blocks the fast-forward. Decide: stash + re-apply into
  `inventory/host_vars/snoc-think-vm.yml` + group membership, or drop it.