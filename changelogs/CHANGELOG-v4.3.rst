=======================================
sbates130272.batesste 4.3 Release Notes
=======================================

.. contents:: Topics

v4.3.0
======

Release Summary
---------------

Fleet-hardening release. lemonade_setup now applies lemond's API key before anything talks to the server and gains Vulkan backend support, rocm_setup can raise the GTT limit on unified-memory hosts and repairs a broken ROCm apt source, fave_packages gains an opt-in old-kernel and DKMS cleanup, and both rocm_setup and lemonade_setup get through check mode.

Minor Changes
-------------

- fave_packages - new opt-in kernel cleanup (fave_packages_kernel_cleanup_enable, fave_packages_kernel_cleanup_keep) that removes old kernels and what they leave behind: DKMS builds, versioned kernel packages whatever their manual/auto mark, residual package config, and unowned module trees, header trees and initrds. The running kernel and the newest two installed kernels are kept.
- lemonade_setup - new variable lemonade_setup_llamacpp_vulkan_args (default empty) passed to lemonade config set as llamacpp.vulkan_args, for example "-ngl 99" to offload every layer to the GPU on the vulkan backend. Mirrors lemonade_setup_llamacpp_rocm_args.
- lemonade_setup - new variable lemonade_setup_loom_args passed to lemonade config set as loom.args, and a check (lemonade_setup_loom_memory_check) that fails when its --memory_bytes budget exceeds the memory the GPU can map.
- rocm_setup - new variable rocm_setup_gtt_size_gib (undefined by default) that raises the GPU-mappable memory (GTT) limit on unified-memory hosts by setting the amdttm and ttm page limits on the kernel command line through a grub drop-in. The role never reboots for it and reports while a reboot is pending. A size above 90% of RAM needs rocm_setup_gtt_allow_above_90_percent.

Security Fixes
--------------

- lemonade_setup - write the API key env file and systemd drop-in, and restart lemond, before any task that talks to lemond. Previously the restart only happened after lemonade config set, so a failure in backend installation or config set left lemond running without API keys, and a rerun did not correct it (https://github.com/sbates130272/batesste-ansible/issues/317).

Bugfixes
--------

- lemonade_setup - install the Vulkan loader and driver (lemonade_setup_vulkan_packages, default libvulkan1, mesa-vulkan-drivers and vulkan-tools) when the llama.cpp backend is vulkan or a vulkan backend is listed in lemonade_setup_backends. The lemonade-server package depends on neither, so on a headless host the vulkan backend found no GPU (https://github.com/sbates130272/batesste-ansible/issues/318).
- lemonade_setup - only pass llamacpp.rocm_bin to lemonade config set when lemonade_setup_llamacpp_backend is rocm. With another backend (for example vulkan) lemond installed the ROCm llama.cpp build and TheRock runtime (about 13 GB) inside the call, which hit the client's 30 s timeout and failed the task on a first run.
- lemonade_setup - the role now gets through ansible-playbook --check. The PPA signing key download is skipped in check mode, where the keyserver rejects the HEAD probe with 405, and the read-only probes run (https://github.com/sbates130272/batesste-ansible/issues/319).
- rocm_setup - fail before changing anything when a rocm-latest version lookup comes back empty, and make rocm-latest retry and report fetch errors. A failed fetch of the repo listing used to write an apt source with no version in its URL, which broke every later apt update on the host.
- rocm_setup - the check that drops a ROCm sources file that breaks the apt refresh is now its own task file, sources_repair.yml, so a playbook can run it before its first apt task. It only removes the file when one of the file's own repos is named in the apt error; before, any apt refresh failure removed it.
- rocm_setup - the role now gets through ansible-playbook --check. The rocm-latest version lookup and the other read-only probes that later tasks depend on run in check mode, so check mode no longer fails on an undefined version or reports changes that a real run would not make (https://github.com/sbates130272/batesste-ansible/issues/319).

v4.2.0
======

Minor Changes
-------------

- go_setup - new role that installs Go from the official go.dev tarball into /usr/local/go. Queries go.dev/dl/?mode=json for the latest stable release by default; pin with go_setup_version. Removes stale golang, golang-go, and gccgo-go apt packages on first run. Adds /etc/profile.d/go.sh for PATH. Wired into homelan-maintain.yml.
- rocm_setup - skip GPU checks when every AMD GPU on the host is bound to vfio-pci or pci-stub (passed through to a VM). amdgpu-bound GPUs still run the full rocminfo and HIP check; a GPU with no driver still fails. Adds ``rocm_setup_run_gpu_checks`` default derived from ``rocm_setup_run_checks``.

Bugfixes
--------

- fave_packages - add ``python3-argcomplete`` as an explicitly installed (non-auto) package. It was previously only an auto-installed dependency of ``pipx``; removing pipx via autoremove silently dropped it and broke tab completion for ``qemu-tool``, ``ktool``, and Ansible commands.

v4.1.0
======

Release Summary
---------------

Tooling and fleet-maintenance release. The new github_cli role installs gh from GitHub's own APT repository, every APT source moves from the deprecated apt_repository module to deb822_repository, and the maintain plays stop deploying dotfiles and tmux scripts into root's home.

Minor Changes
-------------

- docker_setup, github_cli, grafana_setup, hashicorp_repo, rdma_setup - replace the deprecated ansible.builtin.apt_repository with ansible.builtin.deb822_repository. The sources are now written as deb822 .sources files, python3-debian is installed for the module, and the .list files earlier releases wrote are removed.
- fave_packages - add yamllint to the default fave_packages_uv_tools list.
- fave_packages, git_setup - install gh through the github_cli role instead of the Ubuntu package, upgrading hosts that already have it. fave_packages gains fave_packages_gh_enable (default true).
- github_cli - new shared role that installs gh from GitHub's official APT repository (https://cli.github.com/packages) at the latest release. Ubuntu's gh 2.46.0 fails on gh pr edit.
- rdma_setup - add rdma_setup_rdmatop_ppa_fingerprint, the signing key of the rdmatop PPA, used to fetch the key for its deb822 source.

Bugfixes
--------

- All roles - include check_platform, github_cli, hashicorp_repo, rdma_interfaces and rocm_setup by short name instead of the sbates130272.batesste fully qualified name. A fully qualified name resolves only through the collections path, so a play run from a checkout picked up a stale installed copy of those roles. Short names resolve to the checkout's roles/ directory there, and to the same collection when the roles are used from an installed one.
- fave_packages - stop reporting a change on every run for the extra uv tools. They are installed only when missing (forced only over an executable uv does not manage) and then upgraded with uv tool upgrade.
- fave_packages - upgrade the uv-managed ansible, ansible-core and ansible-lint on each run instead of leaving them at the version first installed. The controller is skipped while the play runs from that environment.
- playbooks/dotfiles/deploy.yml - deploy the dotfiles to the login user instead of root. The inventory-wide ansible_become made the play gather facts as root, so the checkout and stow links landed in /root. The play now clears ansible_become and keeps it only for the prerequisite package install.
- tmux_scripts - clone tmux-scripts and TPM into the login user's ~/.tmux instead of /root/.tmux when the inventory sets ansible_become.

v4.0.0
======

Release Summary
---------------

Major version 2.0.0. Broad cleanup across all 28 roles: drop Ubuntu 22.04
(jammy) support, fix variable namespace collisions in 18 roles, consolidate
CI by removing legacy duplicate jobs, standardize SPDX copyright headers
across all defaults and meta files, move example inventory files to
playbooks/inventories/, guard the gh CLI installation in cloud_setup, delete
a stale unsupported-platforms file from github_runner, add defaults/main.yml
to mutt_setup, add CI coverage for aws_grub, check_platform, and
eideticom_scripts, and document prometheus-node-exporter overlap across roles.

Minor Changes
-------------

- Access gathered facts through ``ansible_facts['<name>']`` instead of the legacy injected ``ansible_<name>`` top-level variables across all roles, templates and READMEs. The injected form depends on ``INJECT_FACTS_AS_VARS`` being enabled, so the collection previously failed on controllers that disable it; the ``ansible_facts`` form works either way. Connection and magic variables (``ansible_user``, ``ansible_host``, ``ansible_connection``, ``ansible_port``, ``ansible_ssh_*``, ``ansible_python_interpreter``) are unchanged, as is the ``ansible_kernel`` argument to the ``setup`` module's ``filter`` option, which matches that module's own return keys.
- Add SPDX copyright headers (Apache-2.0) to all defaults/main.yml and meta/main.yml files that were missing them.
- Add ``playbooks/setup-ec2.yml`` to launch a g4ad Ubuntu 24.04 EC2 instance via amazon.aws and configure ROCm, hipFile, and rocm-xio. Declare amazon.aws in requirements.yml and galaxy.yml dependencies.
- Add cloud_setup_install_gh variable (default true) to cloud_setup so the gh CLI installation can be skipped when git_setup already installs it.
- Add defaults/main.yml to mutt_setup, documenting the user-overridable configuration surface alongside the vault-encrypted vars/main.yml.
- Add tests/test.yml and standalone CI workflows for aws_grub, check_platform, and eideticom_scripts, giving all roles at least minimal CI coverage.
- Declare rocm_setup as a tagged dependency of rocm_hipfile_setup so standalone hipFile runs have the same ROCm prerequisite path as rocm-xio.
- Delete roles/github_runner/supported_platforms.yml, a stale file with no Ansible consumer that duplicated information already in meta/main.yml.
- Document prometheus-node-exporter overlap in fave_packages, grafana_setup, and consul_setup READMEs.
- Gate 10 of the 11 update_cache: true apt/package tasks in rocm_setup behind a cache_valid_time window (rocm_setup_apt_cache_valid_time, default 600s), so a single run no longer refreshes the apt cache several times over for indexes it just fetched. The one refresh that directly follows writing rocm.sources, and the apt-get update probe added for the stale-sources recovery above, stay unconditional: apt decides cache freshness purely on the update-success-stamp mtime, which a sources file rewrite never touches, so gating either would risk silently skipping a just-added repo's metadata.
- Make ``playbooks/run-ansible`` prefer this checkout's local ``roles/`` directory instead of dispatching setup roles through the installed collection.
- Move the AWS ROCm XIO EC2 launch flow to ``playbooks/setup-ec2.yml`` and route the launched host through the shared setup role dispatcher.
- Refactor ``playbooks/setup.yml`` so setup recipes select ordered role lists through ``setup_recipe`` while role tags remain optional filters within the selected recipe.
- Remove legacy rocm_setup and grafana_setup duplicate jobs from the main batesste-ansible-ci.yml workflow; coverage is now exclusively provided by the auto-generated per-role workflow files.
- Remove playbooks/group_vars; fold EC2 ROCm XIO defaults into inventory/hosts.yml (all.vars, aws_ec2_launch.vars, aws_rocm_bootstrap.vars) and document optional -e @playbooks/vars/local.yml overrides.
- Replace separate ``playbooks/setup-*.yml`` playbooks with a single ``playbooks/setup.yml`` that selects flows via ``setup_recipe`` values (``newmachine``, ``amd``, etc.). ``run-ansible`` defaults to ``RECIPE=newmachine``.
- fave_packages - add opt-in ``fave_packages_apt_sources_cleanup_enable`` to remove editor backups and package-manager leftovers from ``/etc/apt/sources.list.d`` and warn about ``*.disabled`` source lists. The homelan maintain playbook enables it.
- lemonade_setup - add Ubuntu 26.10 (stonking) support via a new lemonade_setup_deb_ppa_suite_fallback_map that maps stonking to the resolute PPA suite until native stonking builds are published.
- lemonade_setup - add ``lemonade_setup_package_state`` (default ``latest``) so the deb install method upgrades ``lemonade-server`` to each new PPA release and restarts lemond.
- lemonade_setup - new role to install and configure Lemonade LLM server with systemd services (server, model preload, Prometheus exporter). Supports deb and source installation methods.
- maintain - the homelan lemonade play no longer excludes ``amd-laptop``.
- maintain - the homelan play now starts with a safe apt upgrade, warns when a kernel update is installed or waiting on a reboot, and ends with an apt autoremove.
- playbooks/run-ansible — auto-install the local sbates130272.batesste collection when missing. Set FORCE_LOCAL=1 to rebuild and reinstall from the checkout before each run.
- rocm_hipfile_setup - new role to clone, build, and install ROCm hipFile and ROCm/fio hipFile-branch fio with libhipfile enabled. Assumes rocm_setup has already run and supports Ubuntu noble/resolute.
- rocm_setup - add Ubuntu 26.10 (stonking) support via the existing ubuntu2604 TheRock repo path; extend the legacy stream guard to fail on stonking; add an assert for unmapped releases; remove the silent Jinja default fallback from rocm.sources.j2.
- rocm_setup - add ``rocm_setup_cleanup_stale_prefixes`` (default ``true``) to remove ``/opt/rocm/core-<ver>`` directories that no installed package owns after an old therock release is purged.
- rocm_setup - add ``rocm_setup_package_state`` (default ``latest``) so an existing install is upgraded when the repo publishes a newer ROCm release. Previously the package task had no state and never upgraded an installed ``amdrocm``.
- rocm_setup - default ``rocm_setup_rocm_cli_channel`` to ``release`` now that stable ROCm-CLI releases exist; ``nightly`` and explicit tags such as ``v0.3.0`` are also accepted.
- rocm_setup - install ``curl``, ``openssl`` and ``tar`` before running the ROCm-CLI installer, which needs them to download, verify and unpack the release bundle.
- rocm_setup - install the ``rocm-version`` node-exporter textfile collector (script plus hourly systemd timer) that publishes ``rocm_version_info``, ``rocm_hip_version_info`` and the ``amdgpu_dkms_*`` series, and refresh it at the end of every run. Controlled by ``rocm_setup_install_version_collector`` (default ``true``); skipped on hosts without ``prometheus-node-exporter``. The collector previously lived in the batesste-homesetup repo.
- rocm_setup - keep optional extra kernel packages before amdgpu-dkms, but remove unused AWS EC2 DMI/kernel fact detection.
- rocm_setup — add ``rocm_setup_wsl`` enum (``false``, ``legacy``, ``rocdxg``) for WSL installs. The ``rocdxg`` mode installs standard ROCm packages, builds librocdxg from source, and configures ROCDXG environment variables for HIP workloads on WSL2. ``rocm_setup_wsl_install`` remains as a deprecated alias for ``legacy``.

Breaking Changes / Porting Guide
--------------------------------

- Drop Ubuntu 22.04 (jammy) support from fave_packages, git_setup, nvme_exporter_setup, and user_setup roles. All roles now uniformly require Ubuntu 24.04 (noble) or 26.04 (resolute), matching the collection's stated platform policy.
- Move ``playbooks/hosts.yml`` to ``inventory/hosts.yml`` and rename ``playbooks/inventories/hosts-*`` to ``inventory/inventories/hosts-*.yml`` to follow Ansible best practices (inventory under a top-level ``inventory/`` directory, YAML suffix for all inventory files). Update any ``-i`` paths or ``HOSTS=`` overrides: the ``run-ansible`` default is now ``../inventory/hosts.yml`` and ``ansible.cfg`` sets that as the default inventory. The ``kinds:`` workaround in ``.ansible-lint`` is removed as ``inventory/hosts.yml`` now matches the default ``**/inventory/**`` glob.
- lemonade_setup - ``lemonade_setup_no_broadcast`` is replaced by ``lemonade_setup_broadcast`` (inverted, default ``false``) to match the upstream ``broadcast`` config key.

Bugfixes
--------

- Make rocm_xio_setup hardware performance tests opt-in and remove the default /dev/nvme0 controller so the role never targets a root disk unless inventory explicitly configures a safe device.
- Rename the internal calling_role_path_fact variable to <rolename>_calling_role_path_fact in 18 roles (aws_grub, cloud_setup, consul_setup, docker_setup, eideticom_scripts, fave_packages, fio_devel, git_setup, github_runner, grafana_setup, kernel_setup, mutt_setup, nfs_rdma_setup, nvmeof_setup, qemu_setup, tmux_scripts, user_setup, vm_create) to eliminate a latent fact-clobbering collision when multiple roles run in the same play.
- Reset the Ansible connection after rocm_setup adds the target user to the video and render groups so immediate ROCm checks can access /dev/kfd.
- Stop a rocm.sources file left by an earlier run from permanently breaking rocm_setup. Every apt task in rocm_pre runs before main.yml writes that file, so after a stream switch, or a distro upgrade to a release the previously configured repo publishes no dist for, rocm_pre failed with "does not have a Release file" and never reached the task that would have rewritten the sources — making the failure repeat on every later run. rocm_pre now probes the apt refresh and drops the sources file only when that file is what breaks it, so re-runs recover on their own while a healthy host is left untouched.
- Stop rocm_setup failing with "object of type 'dict' has no attribute 'stdout'" on the therock stream. The tasks populating rocm_setup_amdgpu_version and rocm_setup_graphics_version re-spelled their conditions and omitted the "rocm_setup_repo_stream != 'therock'" guard, so they ran and dereferenced .stdout on the skipped rocm-latest lookups. They now reuse the rocm_setup_need_amdgpu_latest and rocm_setup_need_graphics_latest facts, matching how the ROCm and device-metrics-exporter versions are already handled.
- Stop rocm_xio_setup from installing Ubuntu's libhsa-runtime-dev package so ROCm XIO builds rely on the ROCm stack supplied by rocm_setup instead of a distro HSA runtime that can conflict with ROCm repository packages.
- ``user_setup`` / ``git_setup`` — when dotfiles are disabled, add a sourcing loop for ``~/.bashrc.d/`` to ``~/.bashrc`` so that ``~/.bashrc.d/user_setup.sh`` (``DEBIAN_FRONTEND``) and ``~/.bashrc.d/git_setup.sh`` (``GPG_TTY``) are actually loaded in interactive shells.  Both roles use the same ``# {mark} (bashrc.d)`` marker so running them together writes only one loop.  Also add ``state: absent`` tasks to remove the stale ``blockinfile`` blocks written to ``~/.bashrc`` by 3.2.1 so the settings are not applied twice on upgraded hosts.
- lemonade_setup - set lemond ``allowed_origins`` so browser requests through ``tailscale serve`` are no longer rejected with 403 "Origin not allowed". The host's ts.net origin is added automatically and ``lemonade_setup_allowed_origins`` lists extras.
- rocm_setup - a minimal therock install now includes ``amdrocm-amdsmi<ver>`` when the metrics exporter is enabled. Without it gpuagent could not load ``libamd_smi`` and the exporter crash-looped.
- rocm_setup - coerce ``rocm_setup_install_rocm_cli`` with ``| bool`` so a value passed with ``-e`` works.
- rocm_setup - stop the ROCm-CLI installer from editing the user's shell profile.
- rocm_setup - the ROCm-CLI install task reported a change on every run; it now reports one only when the installed binaries differ.
- rocm_setup - the ``rocm-version`` collector now finds ROCm under the newest ``/opt/rocm/core-<ver>`` prefix, so a minimal therock install no longer reports ``rocm_version_present 0``.
- rocm_setup - the role test no longer expects the ROCm-CLI binary when the install is left at its default of off.
- rocm_xio_setup — tag the rocm_setup role dependency so `--tags rocm_xio_setup` does not implicitly re-run rocm_setup.
- uprof_setup — resolve AMDuProfCLI from the amduprof package under /opt/AMDuProf_* and add a symbolic link in /usr/local/bin; the .deb does not add the CLI to PATH.

v2.1.0
======

Release Summary
---------------

Integrate batesste-dotfiles v1.0.2 into user_setup, git_setup, and claude_setup roles, wire up GPG-based git-crypt unlock via vault, install packer via HashiCorp apt repo in fave_packages, and fix TheRock stream version-detection regressions in rocm_setup.

Minor Changes
-------------

- claude_setup — add claude_setup_dotfiles_enable flag (default false). When true, the settings.json template task is skipped so the dotfiles claude stow package (settings.json, CLAUDE.md) remains authoritative.
- fave_packages — install packer via the HashiCorp signed apt repository (https://apt.releases.hashicorp.com), following the same get_url/dearmor/apt_repository pattern used by docker_setup.
- git_setup — add git_setup_dotfiles_enable flag (default false). When true, all git config --global tasks and the GPG_TTY blockinfile are skipped so the stowed .gitconfig remains the authoritative source.
- git_setup — wire up vault_github_token for automated gh auth login on AMD hosts via git_setup_gh_authenticate and git_setup_gh_token inventory vars.
- playbooks/hosts.yml — enable dotfiles v1.0.2 (packages: bash git gh secrets aws claude) for the amd group; user_setup_dotfiles_owns_claude and claude_setup_dotfiles_enable set true; gh auth disabled (dotfiles owns gh/hosts.yml via expand_templates).
- rocm_setup — guard the two rocm_setup_rocm_version population tasks with rocm_setup_repo_stream != 'therock' to avoid clobbering the version when using the TheRock stream.
- user_setup — add GPG private key import from vault (user_setup_gpg_private_key) so git-crypt unlock works before git_setup has run. Key is written to a tempfile, imported with gpg --batch --import (no_log), and deleted immediately.
- user_setup — add dotfiles integration: clone batesste-dotfiles at a pinned version (user_setup_dotfiles_version, default v1.0.0) and run install.sh to stow selected packages. Controlled by user_setup_dotfiles_enable (default false). Installs stow and git-crypt (required by install.sh). DEBIAN_FRONTEND blockinfile is skipped when dotfiles is active. Per-package owns flags (user_setup_dotfiles_owns_emacs, _owns_ssh, _owns_hf) let callers declare which configs the stow packages take over, suppressing the corresponding role tasks.
- user_setup — install gettext-base (envsubst) alongside stow and git-crypt; required by dotfiles v1.0.1 install.sh expand_templates. Dotfiles v1.0.1 consolidates all secrets into a single git-crypt encrypted secrets/.secrets.env, stowed to ~/.secrets.env; gh/hf/ docker tokens are no longer individual encrypted files. The vault- based HuggingFace token write task is removed; tokens are delivered via ~/.secrets.env sourced at login by the stowed .bashrc. git_setup_gh_authenticate disabled for AMD hosts — gh auth is now handled by dotfiles expand_templates writing ~/.config/gh/hosts.yml.

v1.5.0
======

Release Summary
---------------

Auto-install the local collection from playbooks/run-ansible and fix AMD uProf CLI discovery after .deb install.

Minor Changes
-------------

- playbooks/run-ansible — auto-install the local sbates130272.batesste collection when missing. Set FORCE_LOCAL=1 to rebuild and reinstall from the checkout before each run.

Bugfixes
--------

- uprof_setup — resolve AMDuProfCLI from the amduprof package under /opt/AMDuProf_* and add a symbolic link in /usr/local/bin; the .deb does not add the CLI to PATH.

v1.0.0
======

Release Summary
---------------

Initial release of the batesste Ansible collection. All roles previously published as standalone roles are now bundled into a single collection. The geerlingguy.docker and mrlesmithjr.netplan dependencies have been inlined.

Major Changes
-------------

- Added ``docker_setup`` role replacing the standalone ``geerlingguy.docker`` role.
- All inter-role references now use fully qualified collection names (FQCN).
- Inlined netplan bridge configuration into ``qemu_setup``, removing the ``mrlesmithjr.netplan`` dependency.
- Published 20 roles as the ``sbates130272.batesste`` collection.
- Standardised all role metadata to use Apache-2.0 license.
