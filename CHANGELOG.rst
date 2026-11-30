====================================
sbates130272.batesste Release Notes
====================================

.. contents:: Topics

v4.1.0
======

Release Summary
----------------
Tooling and fleet-maintenance release. The new ``github_cli`` role installs
``gh`` from GitHub's own APT repository, every APT source moves from the
deprecated ``apt_repository`` module to ``deb822_repository``, and the
maintain plays stop deploying dotfiles and tmux scripts into root's home.

Minor Changes
--------------
- ``github_cli`` — new shared role that installs ``gh`` from GitHub's
  official APT repository (https://cli.github.com/packages) at the latest
  release. Ubuntu's ``gh`` 2.46.0 fails on ``gh pr edit``.
- ``fave_packages``, ``git_setup`` — install ``gh`` through the ``github_cli``
  role instead of the Ubuntu package, upgrading hosts that already have it.
  ``fave_packages`` gains ``fave_packages_gh_enable`` (default ``true``).
- ``fave_packages`` — add ``yamllint`` to the default
  ``fave_packages_uv_tools`` list.
- ``docker_setup``, ``github_cli``, ``grafana_setup``, ``hashicorp_repo``,
  ``rdma_setup`` — replace the deprecated ``ansible.builtin.apt_repository``
  with ``ansible.builtin.deb822_repository``. The sources are written as
  deb822 ``.sources`` files, ``python3-debian`` is installed for the module,
  and the ``.list`` files earlier releases wrote are removed.
- ``rdma_setup`` — add ``rdma_setup_rdmatop_ppa_fingerprint``, the signing key
  of the rdmatop PPA, used to fetch the key for its deb822 source.

Bugfixes
---------
- ``playbooks/dotfiles/deploy.yml`` — deploy the dotfiles to the login user
  instead of root. The inventory-wide ``ansible_become`` made the play gather
  facts as root, so the checkout and stow links landed in ``/root``.
- ``tmux_scripts`` — clone tmux-scripts and TPM into the login user's
  ``~/.tmux`` instead of ``/root/.tmux`` when the inventory sets
  ``ansible_become``.
- ``fave_packages`` — stop reporting a change on every run for the extra uv
  tools; they are installed only when missing and then upgraded with
  ``uv tool upgrade``.
- ``fave_packages`` — upgrade the uv-managed ``ansible``, ``ansible-core`` and
  ``ansible-lint`` on each run. The controller is skipped while the play runs
  from that environment.
- All roles — include ``check_platform``, ``github_cli``, ``hashicorp_repo``,
  ``rdma_interfaces`` and ``rocm_setup`` by short name instead of the
  ``sbates130272.batesste`` fully qualified name, so a play run from a
  checkout no longer picks up a stale installed copy of those roles.

v4.0.0
======

Release Summary
----------------
Fleet maintenance release. ``fave_packages`` moves from pipx to uv and is
simplified, a minimal therock ROCm install now has a complete layout,
``rocm_setup`` and ``lemonade_setup`` track the latest upstream releases, and
the homelan maintain playbook gains upgrade, cleanup and housekeeping steps.
The major version bump covers a renamed ``lemonade_setup`` variable and the
removal of pipx by ``fave_packages``.

Breaking Changes / Porting Guide
---------------------------------
- ``lemonade_setup`` — ``lemonade_setup_no_broadcast`` is replaced by
  ``lemonade_setup_broadcast`` (inverted, default ``false``) to match the
  upstream ``broadcast`` config key.
- ``fave_packages`` — uv replaces pipx. The role removes the links pipx left
  in ``~/.local/bin``, the ``~/.local/share/pipx`` directory, and the apt
  ``pipx``, ``ansible``, ``ansible-core`` and ``ansible-lint`` packages.
  Reinstall any other pipx-managed tools with ``uv tool install``. On the
  controller (``ansible_connection: local``) the removals are skipped while
  the play itself runs from a non-uv ansible.
- ``rocm_setup`` — ``rocm_setup_package_state`` defaults to ``latest``, so an
  existing install is upgraded whenever the repo publishes a newer ROCm
  release. Set it to ``present`` to keep the installed version.
- ``lemonade_setup`` — ``lemonade_setup_package_state`` defaults to ``latest``,
  so the deb install method upgrades ``lemonade-server`` to each new PPA
  release and restarts lemond.

Minor Changes
--------------
- ``fave_packages`` — install ``ansible``, ``ansible-core``, ``ansible-lint``
  and ``jmespath`` into one ``uv tool`` environment for the login user.
- ``fave_packages`` — add ``gh``, ``jq``, ``shellcheck``, ``python3-jinja2``
  and ``python3-pytest`` to the base package set.
- ``fave_packages`` — add ``fave_packages_extra_packages`` (default ``[]``) for
  host-specific apt packages.
- ``fave_packages`` — add ``fave_packages_uv_system_certs`` (default
  ``false``) to set ``system-certs = true`` in the login user's
  ``~/.config/uv/uv.toml``, for hosts behind a TLS-inspecting proxy.
- ``fave_packages`` — add opt-in ``fave_packages_apt_sources_cleanup_enable``
  to remove editor backups and package-manager leftovers from
  ``/etc/apt/sources.list.d`` and warn about ``*.disabled`` source lists.
- ``fave_packages`` — install every apt package in one transaction with
  ``cache_valid_time``, and replace the 13-task uv install with a release
  lookup, ``uv --version`` and one ``unarchive``.
- ``rocm_setup`` — on a minimal therock install, register the versionless
  ``/opt/rocm/{bin,lib,include,llvm,amdgcn,libexec,share}``, ``/opt/rocm/core``
  and ``/opt/rocm/core-<major>`` paths and the ``/usr/bin`` tool links through
  ``update-alternatives``, under the names the ``amdrocm-core`` metapackage
  uses.
- ``rocm_setup`` — add ``amdrocm-runtime-dev<ver>`` to
  ``rocm_setup_minimal_packages`` for the HIP headers, and export
  ``ROCM_PATH`` from ``/etc/profile.d/rocm.sh``.
- ``rocm_setup`` — add ``rocm_setup_cleanup_stale_prefixes`` (default ``true``)
  to remove ``/opt/rocm/core-<ver>`` directories that no installed package
  owns.
- ``rocm_setup`` — add ``rocm_setup_autoremove_rocm`` and
  ``rocm_setup_cleanup_stale_dkms`` (both default ``true``) to drop orphaned
  dependencies after a ROCm install and amdgpu DKMS trees for kernels that
  are no longer installed.
- ``rocm_setup`` — install the ``rocm-version`` node-exporter textfile
  collector (script plus hourly systemd timer), controlled by
  ``rocm_setup_install_version_collector`` (default ``true``).
- ``rocm_setup`` — default ``rocm_setup_rocm_cli_channel`` to ``release`` and
  install ``curl``, ``openssl`` and ``tar`` before running the ROCm-CLI
  installer.
- ``maintain`` — the homelan playbook now starts with a safe apt upgrade,
  warns when a kernel update is installed or waiting on a reboot, ends with
  an apt autoremove, and no longer excludes ``amd-laptop`` from the lemonade
  play.
- ``maintain`` — add a housekeeping play that removes backup copies and
  dpkg-obsolete conffiles from ``/etc/logrotate.d`` and disables ``openipmi``
  on hosts without an IPMI device.
- ``playbooks`` — add ``playbooks/mutt-setup.yml`` to run the ``mutt_setup``
  role against ``{{ targets }}``.
- ``galaxy.yml`` — leave ``.ansible``, ``.codespellrc``, ``.yamllint``,
  ``ansible.cfg`` and any ``roles/*/files/*.deb`` out of the collection
  artifact.

Bugfixes
---------
- ``fave_packages`` — the uv ansible tools were installed into ``/root/.local``
  and reinstalled on every run when the inventory set ``ansible_become``; the
  user-level tasks now clear it and report a change from uv's own output.
- ``fave_packages`` — drop the ``git-email`` logic, which read package facts
  the role never gathered and so never installed anything.
- ``rocm_setup`` — the ``rocminfo`` and HIP hello-world checks failed with
  ``hipcc: command not found`` on a minimal therock install; they now source
  ``/etc/profile.d/rocm.sh``.
- ``rocm_setup`` — remove Ubuntu's ``rocminfo`` package on the therock stream
  and stop the rocm-xio dependency list reinstalling it, so ``rocminfo``
  resolves to the binary therock ships.
- ``rocm_setup`` — a minimal therock install now includes
  ``amdrocm-amdsmi<ver>`` when the metrics exporter is enabled; without it
  gpuagent could not load ``libamd_smi`` and the exporter crash-looped.
- ``rocm_setup`` — the ``rocm-version`` collector finds ROCm under the newest
  ``/opt/rocm/core-<ver>`` prefix, so a minimal therock install no longer
  reports ``rocm_version_present 0``.
- ``rocm_setup`` — the ROCm-CLI install reported a change on every run and
  edited the user's shell profile; it now does neither.
- ``rocm_setup`` — fix apt breakage from the ``gpuagent-wsl`` package on WSL2:
  use a repacked ``.deb`` with satisfiable dependencies, check the upstream
  package with ``apt-get -s install``, and drop ``--force-depends``.
- ``rocm_setup`` — ``rocm_setup_wsl: rocdxg`` evaluated to ``false`` and
  silently skipped every WSL task; ``gpuagent-wsl`` also hung before creating
  its socket because the service lacked ``HSA_ENABLE_DXG_DETECTION=1``.
- ``lemonade_setup`` — set lemond ``allowed_origins`` so browser requests
  through ``tailscale serve`` are no longer rejected with 403;
  ``lemonade_setup_allowed_origins`` lists extra origins.
- ``lemonade_setup`` — lemond was restarted on every run. The apt sources
  file is no longer rewritten, the restart is notified only when the server
  configuration actually changes, and the PPA signing key is fetched only
  when the keyring is missing.
- ``check_platform``, ``claude_setup``, ``fave_packages``, ``git_setup``,
  ``nvmeof_setup``, ``rdma_setup``, ``rocm_setup``, ``tmux_scripts``,
  ``user_setup`` — add ``| bool`` to ``when`` conditions that use
  ``default(true)`` or ``default(false)``, so values passed with ``-e`` work.

v3.4.0
======

Release Summary
----------------
Performance release: reduce SSH round-trips and redundant apt-cache refreshes
for new-target provisioning; fix rocm_setup staleness-check side-effects,
user_setup snap removal on read-only mounts, and fave_packages GitHub API
rate-limit handling.

Minor Changes
--------------
- ``ansible.cfg`` — enable ``pipelining = True``, eliminating one SSH fork per
  task across all roles.
- ``rocm_setup`` — consolidate 5 sequential ``rocm-latest`` invocations into a
  single ``ONLY_ONE=ALL`` call that emits all versions as YAML in one pass.
- ``rdma_setup`` — add ``cache_valid_time: 600`` to package tasks; gate
  ``update-pciids`` behind an opt-in ``rdma_setup_update_pciids`` flag
  (default ``false``); flip ``rdma_setup_skip_system_upgrade`` default to
  ``true``.
- ``user_setup`` — consolidate 3 sequential ``lineinfile`` SSH config tasks into
  1 ``blockinfile``.
- ``fave_packages`` — drop redundant ``update_cache`` on the ubuntu-extra
  install task.

Bugfixes
---------
- ``rocm_setup`` — guard all version staleness checks against ALL-mode
  side-effects; add explicit stream guards so therock/wsl modes do not
  incorrectly trigger staleness logic.
- ``user_setup`` — add ``failed_when: false`` to snap data directory removal so
  read-only squashfs bind-mounts on GitHub Actions runners do not abort the
  play.
- ``fave_packages`` — tolerate GitHub API rate-limit on uv version lookup;
  ``failed_when: false`` on the URI task with a ``is defined`` guard on the
  download block so uv install is skipped rather than aborting the play when
  the API is unavailable.

v3.3.1
======

Release Summary
----------------
Patch release: fix INJECT_FACTS_AS_VARS deprecation warnings in
check_platform and ansible_env.* references across the collection; fix
~/.bashrc.d snippets never being sourced when dotfiles are disabled.

Bugfixes
---------
- ``check_platform`` — drop ``| default(ansible_<x>)`` fallbacks and use
  only ``ansible_facts['distribution']`` / ``ansible_facts['distribution_release']``
  throughout. Also convert all bare ``ansible_env.*`` fact references in
  claude_setup, fave_packages, git_setup, mutt_setup, and amd_llm_exporter
  to ``ansible_facts['env'][...]``. Eliminates the per-role
  ``INJECT_FACTS_AS_VARS`` deprecation warning on ansible-core 2.21+ and
  prevents hard failures at ansible-core 2.24.
- ``user_setup`` / ``git_setup`` — when dotfiles are disabled, add a
  sourcing loop for ``~/.bashrc.d/`` to ``~/.bashrc`` so that
  ``~/.bashrc.d/user_setup.sh`` (``DEBIAN_FRONTEND``) and
  ``~/.bashrc.d/git_setup.sh`` (``GPG_TTY``) are actually loaded in
  interactive shells. Both roles use the same ``# {mark} (bashrc.d)``
  marker so running them together writes only one loop. Also add
  ``state: absent`` tasks to remove the stale ``blockinfile`` blocks
  written to ``~/.bashrc`` by 3.2.1 so the settings are not applied twice
  on upgraded hosts.

v3.3.0
======

Release Summary
----------------
Add amd-laptop to homelan group, fix gpuagent-wsl Unix socket for WSL2
GPU metrics, remove ptop from fave_packages, and bump dotfiles to v1.17.1.

Minor Changes
--------------
- ``inventory`` — add ``amd-laptop`` to ``homelan`` and ``registry_clients``
  groups so it participates in ``homelan-maintain`` runs (host already had
  ``ansible_connection: local`` in host_vars).
- ``rocm_setup`` — pass ``-s /var/run/gpuagent.sock`` explicitly in the
  gpuagent-wsl systemd drop-in; without it gpuagent-wsl defaults to TCP
  port 50061 while ``amd-metrics-exporter`` expects the Unix socket,
  resulting in no GPU metrics being scraped on WSL2 nodes.
- ``fave_packages`` — remove ``ptop`` install entirely (binary, version
  tracker, defaults, tasks, and README documentation).
- ``user_setup`` — bump ``user_setup_dotfiles_version`` to ``v1.17.1``.

Bugfixes
---------
- ``host_vars/snoc-gaming`` — add missing
  ``rocm_setup_install_metrics_exporter: true`` so the gpuagent-wsl package
  and systemd drop-in are deployed on that host.

v3.2.1
======

Release Summary
----------------
Patch release to fix Galaxy publish failure: add missing README.md
for the tmux_scripts role.

Bugfixes
---------
- ``tmux_scripts`` — add missing ``README.md`` required by Ansible Galaxy.

v3.2.0
======

Release Summary
----------------
Snap removal, tmux_scripts and registry_client roles, native
gpuagent-wsl binary for ROCm WSL2, uv-based fave_packages installs,
dotfiles proxy rework, and CI hardening.

Minor Changes
--------------
- ``user_setup`` — add ``user_setup_disable_snap`` (default true) to
  remove snapd, mask its units, and purge snap data directories.
- ``tmux_scripts`` — new role to clone and install tmux helper scripts;
  wired into maintain and setup recipes.
- ``registry_client`` — new role for homelan Zot registry client with
  pull-through cache, buildkit/containerd config, and WSL2 fixes.
- ``rocm_setup`` — replace LD_PRELOAD shim with native gpuagent-wsl
  binary for WSL2 ROCm support.
- ``fave_packages`` — install uv and ansible via GitHub releases and
  uv tool instead of pip.
- ``dotfiles`` — adopt install.sh v1.16.0 argument changes; rework
  ``--proxy`` and ``--zscaler`` flags.

Bugfixes
---------
- ``ci`` — fix secret handling for setup-amd recipe; pass boolean
  extra-vars as YAML dicts; disable tailscale in lemonade CI.
- ``rocm_setup`` — use ``--force-depends`` for gpuagent-wsl deb
  install; add ``pipefail`` to shell pipe tasks.
- ``fave_packages`` — remove spurious ``v`` prefix from uv download URL.
- ``rdma_setup`` — tolerate rdmatop PPA 503 and rdma-detect non-zero
  exit in CI.
- ``docs`` — use absolute Galaxy URLs for all role links.

v3.1.0
======

Release Summary
----------------
ROCm 10.x support, rocjitsu GPU CI lanes for LLM inference
and ROCm validation, lemonade_setup improvements, and
shields.io badges throughout.

Minor Changes
--------------
- ``rocm_setup`` — add ROCm 10.x minimal package set and
  therock stream version discovery.
- ``lemonade_setup`` — add ``amd-laptop`` to
  ``lemonade_servers`` on port 13306.
- ``ci`` — add rocjitsu vfio-pci GPU CI lane for
  ``rocm_setup``.
- ``ci`` — add rocjitsu LLM inference CI lane for
  ``lemonade_setup`` using the llamacpp:vulkan backend and
  the ``/v1/chat/completions`` endpoint.
- ``docs`` — convert all GitHub Actions CI badges to
  shields.io format.

Bugfixes
---------
- ``lemonade_setup`` — fix backends install skip condition
  and word-boundary regex in backend presence check.
- ``dotfiles`` — fix ansible-lint violations in
  ``deploy.yml`` build tasks.
- ``ci`` — numerous rocjitsu lane stabilisation fixes:
  health check timing, become_user pipelining, vault/sudo
  password stubs, inference endpoint and timeout tuning.

v1.5.0
======

Release Summary
----------------
Auto-install the local collection from
``playbooks/run-ansible`` and fix AMD uProf CLI discovery
after ``.deb`` install.

Minor Changes
--------------
- ``playbooks/run-ansible`` — auto-install the local
  ``sbates130272.batesste`` collection when missing. Set
  ``FORCE_LOCAL=1`` to rebuild and reinstall from the
  checkout before each run.

Bugfixes
---------
- ``uprof_setup`` — resolve ``AMDuProfCLI`` from the
  ``amduprof`` package under ``/opt/AMDuProf_*`` and add
  a symbolic link in ``/usr/local/bin``; the ``.deb`` does
  not add the CLI to PATH.

v1.0.0
======

Release Summary
----------------
Initial release of the batesste Ansible collection. All
roles previously published as standalone roles are now
bundled into a single collection. The geerlingguy.docker
and mrlesmithjr.netplan dependencies have been inlined.

Major Changes
--------------
- Published 20 roles as the ``sbates130272.batesste``
  collection.
- Added ``docker_setup`` role replacing the standalone
  ``geerlingguy.docker`` role.
- Inlined netplan bridge configuration into
  ``qemu_setup``, removing the ``mrlesmithjr.netplan``
  dependency.
- Standardised all role metadata to use Apache-2.0
  license.
- All inter-role references now use fully qualified
  collection names (FQCN).
