#!/usr/bin/env python3
"""
Generate GitHub Actions workflow files for each Ansible role with tests.

This script scans the roles directory for roles that have a tests/ subdirectory
and generates individual workflow files for each one.
"""

import argparse
import yaml
from pathlib import Path
from typing import Dict, List

# Pinned commit SHA for sbates130272/qemu-minimal. Update deliberately when
# picking up qemu-minimal changes; never leave unpinned (HEAD breakage bleeds
# into every rocjitsu CI lane immediately).
QEMU_MINIMAL_REF = "9ec66ea4c905190e91687a344d59a18443b0585a"

# Guard for vault-dependent jobs: run on push/dispatch always, and on PRs only
# when the PR comes from the same repository (not a fork) and is not from
# dependabot. GitHub withholds repo secrets from fork PRs and from dependabot
# pull_request events, so this skips those runs cleanly rather than failing
# deep inside ansible with an opaque decryption error.
SOURCE_REPO = "sbates130272/batesste-ansible"
VAULT_JOB_GUARD = (
    "(github.event_name != 'pull_request' || "
    "github.event.pull_request.head.repo.full_name == github.repository) && "
    "github.actor != 'dependabot[bot]'"
)

# Configuration for role-specific settings
ROLE_CONFIGS = {
    "aws_ec2_setup": {
        "free_disk_space": False,
        "extra_vars": {
            "aws_ec2_setup_output_dir": "/tmp/aws-ec2-templates",
        },
        "verification_commands": [
            "ls -la /tmp/aws-ec2-templates || true",
            "test -f /tmp/aws-ec2-templates/g4ad-rocm-xio-instance.yaml || true",
            "test -f /tmp/aws-ec2-templates/hosts-g4ad-rocm-xio.yml || true",
        ],
        "needs_vault": False,
    },
    "rocm_setup": {
        "free_disk_space": True,
        "extra_vars": {
            "rocm_setup_repo_stream": "${{ matrix.runs-on == 'ubuntu-26.04' && 'therock' || 'legacy' }}",
            "rocm_setup_wsl": False,
            "rocm_setup_rocm_version": "latest",
            "rocm_setup_amdgpu_version": "latest",
            "rocm_setup_run_checks": False,
            "rocm_setup_install_metrics_exporter": False,
            "rocm_setup_install_kernel_driver": False,
            "rocm_setup_skip_system_upgrade": True,
            "rocm_setup_install_rocm_cli": True,
            "rocm_setup_install_hipfile": False,
            "rocm_setup_install_xrocmtop": False,
        },
        "verification_commands": [
            "systemctl status amdgpu-dkms || true",
            "dpkg -l | grep rocm || true",
            "test -x /home/rocm_user/.local/bin/rocm",
            "/home/rocm_user/.local/bin/rocm --version",
        ],
        "needs_vault": False,
        "extra_jobs": [
            {
                "name_suffix": "therock",
                "extra_vars": {
                    "rocm_setup_repo_stream": "therock",
                    "rocm_setup_therock_channel": "stable",
                    "rocm_setup_wsl": False,
                    "rocm_setup_run_checks": True,
                    "rocm_setup_run_gpu_checks": False,
                    "rocm_setup_install_metrics_exporter": True,
                    "rocm_setup_install_kernel_driver": False,
                    "rocm_setup_skip_system_upgrade": True,
                    "rocm_setup_install_rocm_cli": True,
                    "rocm_setup_install_hipfile": False,
                    "rocm_setup_install_xrocmtop": False,
                },
                "verification_commands": [
                    "dpkg -l | grep rocm || true",
                    "dpkg -l | grep amdrocm || true",
                    "cat /etc/apt/sources.list.d/rocm.sources || true",
                    "test -x /home/rocm_user/.local/bin/rocm",
                    "/home/rocm_user/.local/bin/rocm --version",
                ],
            },
        ],
        "raw_workflow_files": {
            "rocjitsu": """\
name: batesste-ansible - rocm_setup rocjitsu CI
'on':
  workflow_dispatch: {}
  pull_request:
    branches:
      - main
    paths:
      - roles/rocm_setup/**
      - .github/workflows/batesste-ansible-rocm_setup-rocjitsu-ci.yml

env:
  ROCJITSU_IMAGE: docker.io/sbates130272/batesste-ci-images-ubuntu-rocm-rocjitsu:20260929.g2bdbd16-rocjitsu.f2d13fb
  QEMU_IMAGE: docker.io/sbates130272/batesste-ci-images-ubuntu-qemu-libvfio-user:20260929.g2bdbd16-qemu11.1.2-vfu.8039244
  VM_IMAGES_DIR: /var/lib/qemu-tool/images

jobs:
  rocm_setup-rocjitsu-test:
    name: rocm_setup - rocjitsu vfio-pci minimal HIP CI
    runs-on: ubuntu-latest
    timeout-minutes: 120
    container:
      image: docker.io/sbates130272/batesste-ci-images-ubuntu-qemu-libvfio-user:20260929.g2bdbd16-qemu11.1.2-vfu.8039244
      options: >-
        --device /dev/kvm
        -v /var/run/docker.sock:/var/run/docker.sock
        -v /var/lib/qemu-tool:/var/lib/qemu-tool
    steps:
    - name: Check out batesste-ansible
      uses: actions/checkout@v7.0.1
      with:
        path: batesste-ansible
    - name: Check out qemu-minimal
      uses: actions/checkout@v7.0.1
      with:
        repository: sbates130272/qemu-minimal
        ref: QEMU_MINIMAL_REF_PLACEHOLDER
        path: qemu-minimal
    - name: Verify KVM is available
      run: |
        test -c /dev/kvm || { echo "::error::/dev/kvm missing"; exit 1; }
        python3 -c "import os, fcntl; fcntl.ioctl(os.open('/dev/kvm', os.O_RDWR), 0xAE00, 0)"
    - name: Install qemu-tool from qemu-minimal source
      run: pip install --break-system-packages -e ./qemu-minimal/qemu
    - name: Generate SSH keypair
      run: |
        mkdir -p "$HOME/.ssh"
        ssh-keygen -t rsa -q -f "$HOME/.ssh/id_rsa" -N ""
        [ "$HOME" = /root ] || { rm -rf /root/.ssh && ln -s "$HOME/.ssh" /root/.ssh; }
    - name: Stage qemu-tool source for QEMU sibling container
      run: |
        mkdir -p /var/lib/qemu-tool/src
        cp -r qemu-minimal/qemu /var/lib/qemu-tool/src/
    - name: Install batesste-ansible pip packages
      run: python3 -m pip install --break-system-packages -r batesste-ansible/requirements.txt
    - name: Install batesste Ansible collections
      run: |
        ansible-galaxy collection install -r batesste-ansible/requirements.yml
        ansible-galaxy collection install -r qemu-minimal/ansible/requirements.yml
        cd batesste-ansible && ansible-galaxy collection build --force
        ansible-galaxy collection install sbates130272-batesste-*.tar.gz --force
    - name: Pull CI images
      run: |
        docker pull "$ROCJITSU_IMAGE"
        docker pull "$QEMU_IMAGE"
    - name: Generate VM with vm-rocjitsu playbook
      env:
        GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        ANSIBLE_EXTRA_ARGS: >-
          -e
          {"git_setup_enable_gpg_signing":false,"user_setup_dotfiles_enable":false,"rocm_setup_skip_system_upgrade":true}
      run: |
        qemu-tool gen-vm \\
          --vm-name rocm-minimal-test \\
          --release resolute \\
          --username ubuntu \\
          --password password \\
          --packages none \\
          --size 32 \\
          --images /var/lib/qemu-tool/images \\
          --ansible-playbook qemu-minimal/ansible/playbooks/vm-rocjitsu.yml
    - name: Bring up rocjitsu compose stack
      working-directory: qemu-minimal/qemu/compose/vfio-user-rocjitsu-vm
      env:
        VM_NAME: rocm-minimal-test
        QEMU_TOOL_SRC: /var/lib/qemu-tool/src
        VM_VCPUS: "2"
        VM_VMEM: "4096"
        VM_SHM_SIZE: "5g"
      run: |
        docker compose up --detach
        echo "Compose stack started"
    - name: Join the compose network
      run: docker network connect vfio-user-rocjitsu-vm_default "$(cat /etc/hostname)"
    - name: Wait for rocjitsu server healthy
      working-directory: qemu-minimal/qemu/compose/vfio-user-rocjitsu-vm
      run: |
        for i in $(seq 1 30); do
          health=$(docker compose ps --format json rocjitsu \\
            | python3 -c "import sys,json; s=json.load(sys.stdin); print(s.get('Health',''))" \\
            2>/dev/null || true)
          [ "$health" = "healthy" ] && break
          sleep 2
        done
        [ "$health" = "healthy" ] || (docker compose logs rocjitsu && exit 1)
        echo "rocjitsu server healthy"
    - name: Wait for VM SSH (180s timeout)
      run: |
        elapsed=0
        while [ $elapsed -lt 180 ]; do
          if ssh -o ConnectTimeout=1 \\
                 -o NoHostAuthenticationForLocalhost=yes \\
                 -o StrictHostKeyChecking=no \\
                 -p 2222 ubuntu@qemu true 2>/dev/null; then
            echo "VM ready after ${elapsed}s"
            exit 0
          fi
          sleep 2; elapsed=$((elapsed + 2))
        done
        echo "VM failed to boot in time"
        exit 1
    - name: Load amdgpu via amdgpu-probe
      timeout-minutes: 5
      run: |
        ssh -o NoHostAuthenticationForLocalhost=yes -o StrictHostKeyChecking=no \\
            -o ConnectTimeout=10 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 \\
            -p 2222 ubuntu@qemu "sudo timeout 120 /usr/local/bin/amdgpu-probe"
        echo "amdgpu-probe completed"
    - name: Verify GPU KFD node present
      run: |
        gpus=$(ssh -o NoHostAuthenticationForLocalhost=yes -o StrictHostKeyChecking=no \\
            -p 2222 ubuntu@qemu \\
            "cat /sys/class/kfd/kfd/topology/nodes/*/name 2>/dev/null | grep -c .")
        [ "$gpus" -ge 1 ] || { echo "no GPU KFD node"; exit 1; }
        echo "GPU KFD node present ($gpus)"
    - name: Compile and run HIP hello-world
      timeout-minutes: 10
      run: |
        scp -o NoHostAuthenticationForLocalhost=yes -o StrictHostKeyChecking=no \\
            -P 2222 batesste-ansible/roles/rocm_setup/files/hip-hello-world.cpp ubuntu@qemu:/tmp/
        ssh -o NoHostAuthenticationForLocalhost=yes -o StrictHostKeyChecking=no \\
            -p 2222 ubuntu@qemu \\
            "bash -l -c 'hipcc /tmp/hip-hello-world.cpp -o /tmp/hip-hello-world && /tmp/hip-hello-world'"
    - name: Dump guest dmesg on failure
      if: failure()
      timeout-minutes: 2
      run: |
        ssh -o NoHostAuthenticationForLocalhost=yes -o StrictHostKeyChecking=no \\
            -o ConnectTimeout=10 -p 2222 ubuntu@qemu "sudo dmesg | tail -200" || true
    - name: Show compose logs on failure
      if: failure()
      working-directory: qemu-minimal/qemu/compose/vfio-user-rocjitsu-vm
      run: docker compose logs""",
        },
    },
    "rocm_xio_setup": {
        "free_disk_space": True,
        "extra_vars": {
            "rocm_setup_wsl": False,
            "rocm_setup_rocm_version": "latest",
            "rocm_setup_amdgpu_version": "latest",
            "rocm_setup_run_checks": False,
            "rocm_setup_install_metrics_exporter": False,
            "rocm_setup_install_kernel_driver": False,
            "rocm_setup_skip_reboot": True,
            "rocm_setup_skip_system_upgrade": True,
            "rocm_xio_setup_repo_version": "v0.1.0",
            "rocm_xio_setup_force_clone": True,
            "rocm_xio_setup_run_basic_checks": False,
            "rocm_xio_setup_run_perf_tests": False,
        },
        "verification_commands": [
            "dpkg -l | grep rocm || true",
            "test -d ~/Projects/rocm-xio || true",
        ],
        "needs_vault": False,
    },
    "rocm_hipfile_setup": {
        "free_disk_space": True,
        "extra_vars": {
            "rocm_hipfile_setup_install": True,
            "rocm_hipfile_setup_run_checks": False,
            "rocm_setup_rocm_version": "latest",
            "rocm_setup_amdgpu_version": "latest",
            "rocm_setup_wsl": False,
            "rocm_setup_run_checks": False,
            "rocm_setup_install_metrics_exporter": False,
            "rocm_setup_install_kernel_driver": False,
            "rocm_setup_skip_reboot": True,
            "rocm_setup_skip_system_upgrade": True,
        },
        "verification_commands": [],
        "needs_vault": False,
    },
    "lemonade_setup": {
        "free_disk_space": False,
        "extra_vars": {
            "lemonade_setup_install_method": "deb",
            "lemonade_setup_llamacpp_backend": "cpu",
            "lemonade_setup_run_rocm_setup": False,
            "lemonade_setup_start_service": False,
            "lemonade_setup_preload_enabled": False,
            "lemonade_setup_exporter_enabled": False,
            "vault_lemonade_setup_api_key": "test_ci_api_key_placeholder",
            "vault_lemonade_setup_admin_api_key": "test_ci_admin_api_key_placeholder",
            "lemonade_setup_tailscale_serve": False,
        },
        "verification_commands": [
            "which lemonade-server || true",
            "dpkg -l | grep lemonade || true",
            "cat /etc/lemonade/lemonade.conf || true",
            "systemctl status lemonade-server || true",
        ],
        "needs_vault": False,
        "raw_workflow_files": {
            "rocjitsu": """\
name: batesste-ansible - lemonade_setup rocjitsu CI
'on':
  workflow_dispatch: {}
  pull_request:
    branches:
      - main
    paths:
      - roles/lemonade_setup/**
      - roles/rocm_setup/**
      - .github/workflows/batesste-ansible-lemonade_setup-rocjitsu-ci.yml

env:
  ROCJITSU_IMAGE: docker.io/sbates130272/batesste-ci-images-ubuntu-rocm-rocjitsu:20260929.g2bdbd16-rocjitsu.f2d13fb
  QEMU_IMAGE: docker.io/sbates130272/batesste-ci-images-ubuntu-qemu-libvfio-user:20260929.g2bdbd16-qemu11.1.2-vfu.8039244
  VM_IMAGES_DIR: /var/lib/qemu-tool/images
  LEMONADE_API_KEY: ci_lemonade_api_key_rocjitsu
  LEMONADE_ADMIN_API_KEY: ci_lemonade_admin_api_key_rocjitsu

jobs:
  lemonade_setup-rocjitsu-test:
    name: lemonade_setup - rocjitsu vfio-user LLM inference CI
    runs-on: ubuntu-latest
    timeout-minutes: 120
    container:
      image: docker.io/sbates130272/batesste-ci-images-ubuntu-qemu-libvfio-user:20260929.g2bdbd16-qemu11.1.2-vfu.8039244
      options: >-
        --device /dev/kvm
        -v /var/run/docker.sock:/var/run/docker.sock
        -v /var/lib/qemu-tool:/var/lib/qemu-tool
    steps:
    - name: Check out batesste-ansible
      uses: actions/checkout@v7.0.1
      with:
        path: batesste-ansible
    - name: Check out qemu-minimal
      uses: actions/checkout@v7.0.1
      with:
        repository: sbates130272/qemu-minimal
        ref: QEMU_MINIMAL_REF_PLACEHOLDER
        path: qemu-minimal
    - name: Verify KVM is available
      run: |
        test -c /dev/kvm || { echo "::error::/dev/kvm missing"; exit 1; }
        python3 -c "import os, fcntl; fcntl.ioctl(os.open('/dev/kvm', os.O_RDWR), 0xAE00, 0)"
    - name: Install qemu-tool from qemu-minimal source
      run: pip install --break-system-packages -e ./qemu-minimal/qemu
    - name: Generate SSH keypair
      run: |
        mkdir -p "$HOME/.ssh"
        ssh-keygen -t rsa -q -f "$HOME/.ssh/id_rsa" -N ""
        [ "$HOME" = /root ] || { rm -rf /root/.ssh && ln -s "$HOME/.ssh" /root/.ssh; }
    - name: Stage qemu-tool source for QEMU sibling container
      run: |
        mkdir -p /var/lib/qemu-tool/src
        cp -r qemu-minimal/qemu /var/lib/qemu-tool/src/
    - name: Install batesste-ansible pip packages
      run: python3 -m pip install --break-system-packages -r batesste-ansible/requirements.txt
    - name: Install batesste Ansible collections
      run: |
        ansible-galaxy collection install -r batesste-ansible/requirements.yml
        ansible-galaxy collection install -r qemu-minimal/ansible/requirements.yml
        cd batesste-ansible && ansible-galaxy collection build --force
        ansible-galaxy collection install sbates130272-batesste-*.tar.gz --force
    - name: Pull CI images
      run: |
        docker pull "$ROCJITSU_IMAGE"
        docker pull "$QEMU_IMAGE"
    - name: Generate VM with vm-rocjitsu playbook
      env:
        GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        ANSIBLE_EXTRA_ARGS: >-
          -e
          {"git_setup_enable_gpg_signing":false,"user_setup_dotfiles_enable":false,"rocm_setup_skip_system_upgrade":true}
      run: |
        qemu-tool gen-vm \\
          --vm-name lemonade-test \\
          --release resolute \\
          --username ubuntu \\
          --password password \\
          --packages none \\
          --size 32 \\
          --images /var/lib/qemu-tool/images \\
          --ansible-playbook qemu-minimal/ansible/playbooks/vm-rocjitsu.yml
    - name: Bring up rocjitsu compose stack
      working-directory: qemu-minimal/qemu/compose/vfio-user-rocjitsu-vm
      env:
        VM_NAME: lemonade-test
        QEMU_TOOL_SRC: /var/lib/qemu-tool/src
        VM_VCPUS: "2"
        VM_VMEM: "4096"
        VM_SHM_SIZE: "5g"
      run: |
        docker compose up --detach
        echo "Compose stack started"
    - name: Join the compose network
      run: docker network connect vfio-user-rocjitsu-vm_default "$(cat /etc/hostname)"
    - name: Wait for rocjitsu server healthy
      working-directory: qemu-minimal/qemu/compose/vfio-user-rocjitsu-vm
      run: |
        for i in $(seq 1 30); do
          health=$(docker compose ps --format json rocjitsu \\
            | python3 -c "import sys,json; s=json.load(sys.stdin); print(s.get('Health',''))" \\
            2>/dev/null || true)
          [ "$health" = "healthy" ] && break
          sleep 2
        done
        [ "$health" = "healthy" ] || (docker compose logs rocjitsu && exit 1)
        echo "rocjitsu server healthy"
    - name: Wait for VM SSH (180s timeout)
      run: |
        elapsed=0
        while [ $elapsed -lt 180 ]; do
          if ssh -o ConnectTimeout=1 \\
                 -o NoHostAuthenticationForLocalhost=yes \\
                 -o StrictHostKeyChecking=no \\
                 -p 2222 ubuntu@qemu true 2>/dev/null; then
            echo "VM ready after ${elapsed}s"
            exit 0
          fi
          sleep 2; elapsed=$((elapsed + 2))
        done
        echo "VM failed to boot in time"
        exit 1
    - name: Load amdgpu via amdgpu-probe
      timeout-minutes: 5
      run: |
        ssh -o NoHostAuthenticationForLocalhost=yes -o StrictHostKeyChecking=no \\
            -o ConnectTimeout=10 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 \\
            -p 2222 ubuntu@qemu "sudo timeout 120 /usr/local/bin/amdgpu-probe"
        echo "amdgpu-probe completed"
    - name: Verify GPU KFD node present
      run: |
        gpus=$(ssh -o NoHostAuthenticationForLocalhost=yes -o StrictHostKeyChecking=no \\
            -p 2222 ubuntu@qemu \\
            "cat /sys/class/kfd/kfd/topology/nodes/*/name 2>/dev/null | grep -c .")
        [ "$gpus" -ge 1 ] || { echo "no GPU KFD node"; exit 1; }
        echo "GPU KFD node present ($gpus)"
    - name: Write Ansible inventory for lemonade_setup
      run: |
        cat > /tmp/hosts-lemonade-rocjitsu.yml <<'EOF'
        all:
          hosts:
            lemonade-vm:
              ansible_host: qemu
              ansible_port: 2222
              ansible_user: ubuntu
              ansible_ssh_extra_args: >-
                -o NoHostAuthenticationForLocalhost=yes
                -o StrictHostKeyChecking=no
              lemonade_setup_install_method: deb
              lemonade_setup_llamacpp_backend: vulkan
              lemonade_setup_run_rocm_setup: false
              lemonade_setup_tailscale_serve: false
              lemonade_setup_start_service: true
              lemonade_setup_broadcast: false
              lemonade_setup_backends:
                - llamacpp:vulkan
              vault_lemonade_setup_api_key: ci_lemonade_api_key_rocjitsu
              vault_lemonade_setup_admin_api_key: ci_lemonade_admin_api_key_rocjitsu
        EOF
    - name: Update apt cache on VM
      run: |
        ssh -o NoHostAuthenticationForLocalhost=yes -o StrictHostKeyChecking=no \\
            -p 2222 ubuntu@qemu \\
            "sudo apt-get update -qq"
    - name: Deploy lemonade_setup role to VM
      working-directory: batesste-ansible
      env:
        ANSIBLE_ROLES_PATH: ${{ github.workspace }}/batesste-ansible/roles
        ANSIBLE_COLLECTIONS_PATH: >-
          ${{ github.workspace }}/batesste-ansible/collections:~/.ansible/collections
        ANSIBLE_SSH_ARGS: >-
          -o StrictHostKeyChecking=no
          -o NoHostAuthenticationForLocalhost=yes
          -o ControlMaster=auto
          -o ControlPersist=60s
        ANSIBLE_PIPELINING: "true"
      run: |
        echo "placeholder" > playbooks/sudo-password
        echo "placeholder" > playbooks/vault-password
        ansible-playbook -v \\
          -i /tmp/hosts-lemonade-rocjitsu.yml \\
          -e targets=all \\
          playbooks/lemonade/deploy.yml
    - name: Wait for lemond healthy (180s timeout)
      run: |
        elapsed=0
        healthy=0
        while [ $elapsed -lt 180 ]; do
          if ssh -o NoHostAuthenticationForLocalhost=yes -o StrictHostKeyChecking=no \\
              -p 2222 ubuntu@qemu \\
              "curl -sf -H 'Authorization: Bearer ci_lemonade_api_key_rocjitsu' http://127.0.0.1:13305/api/v0/health | grep -q 'status'" \\
              2>/dev/null; then
            healthy=1
            break
          fi
          sleep 5; elapsed=$((elapsed + 5))
        done
        [ $healthy -eq 1 ] || { echo "lemond not healthy after ${elapsed}s"; exit 1; }
        echo "lemond healthy after ${elapsed}s"
        sleep 10
    - name: Pull test model into lemond cache
      timeout-minutes: 10
      run: |
        ssh -o NoHostAuthenticationForLocalhost=yes -o StrictHostKeyChecking=no \\
            -p 2222 ubuntu@qemu \\
            "LEMONADE_API_KEY=ci_lemonade_api_key_rocjitsu lemonade pull Tiny-Test-Model-GGUF"
    - name: Run minimal LLM inference test
      timeout-minutes: 15
      run: |
        ssh -o NoHostAuthenticationForLocalhost=yes -o StrictHostKeyChecking=no \\
            -p 2222 ubuntu@qemu bash <<'EOSSH'
        set -e
        API_KEY=ci_lemonade_api_key_rocjitsu
        MODEL=Tiny-Test-Model-GGUF
        # Use /api/v1/chat/completions (correct path in lemonade v2026.40+).
        # thinking:false prevents Qwen3-style models returning empty content
        # with the answer buried in reasoning_content.
        PAYLOAD='{"model":"'"$MODEL"'",'
        PAYLOAD="$PAYLOAD"'"messages":[{"role":"user",'
        PAYLOAD="$PAYLOAD"'"content":"What is 2+2? Reply with just the number."}],'
        PAYLOAD="$PAYLOAD"'"max_tokens":20,"stream":false,"thinking":false}'
        elapsed=0
        while [ $elapsed -lt 300 ]; do
          out=$(curl -s --max-time 60 \\
            -H "Authorization: Bearer $API_KEY" \\
            -H "Content-Type: application/json" \\
            -d "$PAYLOAD" \\
            http://127.0.0.1:13305/api/v1/chat/completions 2>/dev/null || true)
          [ -z "$out" ] && echo "No response (lemond may be loading)" && sleep 5 && elapsed=$((elapsed + 5)) && continue
          echo "Response: $out"
          if echo "$out" | python3 -c "
        import sys, json
        d = json.load(sys.stdin)
        if 'error' in d:
            print('Error:', d['error'], file=sys.stderr)
            raise SystemExit(1)
        content = d['choices'][0]['message']['content']
        print('Inference response:', content)
        assert content.strip(), 'empty response'
        "; then
            echo "LLM inference test passed"
            exit 0
          fi
          sleep 5; elapsed=$((elapsed + 5))
        done
        echo "Inference test timed out after ${elapsed}s"
        echo "Last response: $out"
        exit 1
        EOSSH
    - name: Dump guest dmesg on failure
      if: failure()
      timeout-minutes: 2
      run: |
        ssh -o NoHostAuthenticationForLocalhost=yes -o StrictHostKeyChecking=no \\
            -o ConnectTimeout=10 -p 2222 ubuntu@qemu "sudo dmesg | tail -200" || true
    - name: Show lemond journal on failure
      if: failure()
      run: |
        ssh -o NoHostAuthenticationForLocalhost=yes -o StrictHostKeyChecking=no \\
            -o ConnectTimeout=10 -p 2222 ubuntu@qemu \\
            "sudo journalctl -u lemond --no-pager -n 100" || true
    - name: Show compose logs on failure
      if: failure()
      working-directory: qemu-minimal/qemu/compose/vfio-user-rocjitsu-vm
      run: docker compose logs""",
        },
    },
    "grafana_setup": {
        "free_disk_space": False,
        "extra_vars": {
            "vault_grafana_setup_password": "test_ci_password_123",
            "grafana_setup_discover_node_exporters": False,
            "grafana_setup_discover_amd_gpu_exporters": False,
            "grafana_setup_version": "13.0.1",
        },
        "verification_commands": [
            "systemctl status grafana-server || true",
            "systemctl status prometheus || true",
            "systemctl status prometheus-node-exporter || true",
            "curl -s http://localhost:3000/api/health || true",
            "curl -s http://localhost:9090/-/healthy || true",
            "curl -s http://localhost:9100/metrics | head -10 || true",
        ],
        "needs_vault": False,
    },
    "rdma_setup": {
        "free_disk_space": False,
        "extra_vars": {
            "rdma_setup_skip_system_upgrade": True,
        },
        "verification_commands": [
            "dpkg -l | grep rdma || true",
            "ls -la /usr/bin/*ibv* || true",
        ],
        "needs_vault": False,
        "hold_snap_packages": True,
    },
    "git_setup": {
        "free_disk_space": False,
        "extra_vars": {
            "git_setup_enable_gpg_signing": False,
            "git_setup_gh_authenticate": True,
        },
        "verification_commands": [
            "git --version",
            "gh --version",
            "git config --global --list",
            "gh auth status || true",
        ],
        "needs_vault": False,
        "needs_github_token": True,
    },
    "github_runner": {
        "free_disk_space": False,
        "extra_vars": {
            "github_runner_url": "https://github.com/sbates130272/batesste-ansible",
            "github_runner_token": "",  # Token not available in CI, test will skip
        },
        "verification_commands": [
            "id github-runner || true",
            "ls -la /opt/github-runner || true",
            "systemctl status github-runner || true",
        ],
        "needs_vault": False,
        "needs_github_token": False,
    },
    "mutt_setup": {
        "free_disk_space": False,
        "extra_vars": {},
        "verification_commands": [
            "mutt -v | head -5",
            "ls -la ~/.mutt/ || true",
            "ls -la ~/.mutt/scripts/mutt_oauth2.py || true",
            "ls -la ~/.mutt/tokens/ || true",
        ],
        "needs_vault": True,
        "needs_github_token": False,
    },
    "nvme_exporter_setup": {
        "free_disk_space": False,
        "extra_vars": {
            "nvme_exporter_setup_install": False,
        },
        "verification_commands": [
            "which nvme || true",
        ],
        "needs_vault": False,
    },
    "nvmeof_setup": {
        "free_disk_space": False,
        "extra_vars": {
            "nvmeof_setup_create_service": False,
            "nvmeof_setup_cleanup": False,
        },
        "verification_commands": [
            "nvme version || true",
            "lsmod | grep nvme || true",
            "which nvme || true",
            "ls -la /sys/kernel/config/ || true",
        ],
        "needs_vault": False,
        "needs_github_token": False,
        "workflow_dispatch_only": True,
    },
    "nfs_rdma_setup": {
        "free_disk_space": False,
        "extra_vars": {
            "nfs_rdma_setup_configure_firewall": False,
        },
        "verification_commands": [
            "dpkg -l | grep nfs-kernel-server || true",
            "grep -E '^[^#].*nfsrdma' /etc/nfs.conf || true",
            "systemctl is-active nfs-server || true",
            "lsmod | grep rpcrdma || true",
        ],
        "needs_vault": False,
        "needs_github_token": False,
        "workflow_dispatch_only": True,
    },
    "uprof_setup": {
        "free_disk_space": False,
        "extra_vars": {
            "uprof_setup_skip_amd_check": True,
        },
        "verification_commands": [
            "dpkg -l | grep amduprof || true",
            "AMDuProfCLI --version || true",
        ],
        "needs_vault": False,
        "needs_github_token": False,
        "workflow_dispatch_only": True,
    },
    "claude_setup": {
        "free_disk_space": False,
        "extra_vars": {
            "vault_claude_setup_api_key": "test_ci_api_key_placeholder",
            "claude_setup_proxy_upstream": "http://localhost:8000",
            "claude_setup_proxy_port": 8888,
        },
        "verification_commands": [
            "node --version || true",
            "npm --version || true",
            "which claude || npm list -g @anthropic-ai/claude-code || true",
            "nginx -v || true",
            "systemctl status nginx || true",
            "cat ~/.claude/settings.json || true",
            "ss -tlnp | grep 8888",
            "curl -v --proxy http://127.0.0.1:8888 https://llm-api.amd.com/Anthropic || true",
        ],
        "needs_vault": False,
    },
    "aws_grub": {
        "free_disk_space": False,
        "extra_vars": {},
        "verification_commands": [
            "ls -la /etc/default/grub.d/50-cloudimg-settings.cfg || true",
            "cat /etc/default/grub.d/50-cloudimg-settings.cfg || true",
        ],
        "needs_vault": False,
    },
    "check_platform": {
        "free_disk_space": False,
        "extra_vars": {},
        "verification_commands": [
            "echo 'check_platform smoke test complete'",
        ],
        "needs_vault": False,
    },
    "eideticom_scripts": {
        "free_disk_space": False,
        "extra_vars": {
            "username": "runner",
        },
        "verification_commands": [
            "grep -q eideticom-scripts ~/.bashrc && echo 'PATH block found' || true",
        ],
        "needs_vault": False,
    },
    "user_setup": {
        "free_disk_space": False,
        "extra_vars": {
            "username": "runner",
            "user_setup_unprivileged": True,
            "user_setup_dotfiles_enable": False,
        },
        "verification_commands": [
            "id runner",
            "ls -la ~/.bashrc || true",
        ],
        "needs_vault": False,
    },
    "fave_packages": {
        "free_disk_space": False,
        "extra_vars": {
            "fave_packages_uv_enable": False,
            "fave_packages_ptop_enable": False,
            "fave_packages_ansible_enable": False,
        },
        "verification_commands": [
            "git --version",
            "stow --version",
            "dpkg -l | grep git-crypt || true",
            "dpkg -l | grep gettext-base || true",
            "tmux -V",
            "emacs --version | head -1",
            "pipx --version",
        ],
        "needs_vault": False,
        "needs_github_token": True,
    },
    "tmux_scripts": {
        "free_disk_space": False,
        "extra_vars": {
            "username": "runner",
            "tmux_scripts_force": True,
        },
        "verification_commands": [
            "ls -la ~/.tmux.conf || true",
        ],
        "needs_vault": False,
        "workflow_dispatch_only": True,
    },
    "cloud_setup": {
        "free_disk_space": False,
        "extra_vars": {
            "cloud_setup_install_gh": True,
        },
        "verification_commands": [
            "aws --version || true",
            "gh --version || true",
        ],
        "needs_vault": True,
    },
    "consul_setup": {
        "free_disk_space": False,
        "extra_vars": {
            "consul_setup_start_service": False,
            "username": "runner",
        },
        "verification_commands": [
            "consul version || true",
            "dpkg -l | grep consul || true",
        ],
        "needs_vault": True,
    },
    "docker_setup": {
        "free_disk_space": False,
        "extra_vars": {
            "docker_setup_users": ["runner"],
        },
        "verification_commands": [
            "docker --version",
            "docker info || true",
        ],
        "needs_vault": False,
    },
    "registry_client": {
        "free_disk_space": False,
        "extra_vars": {
            "registry_client_enabled": True,
            "registry_client_configure_docker": True,
            "registry_client_configure_podman": False,
            "registry_client_configure_containerd": False,
            "registry_client_reload_docker": False,
        },
        "verification_commands": [
            "cat /etc/docker/daemon.json || true",
            "grep -q 'snoc-strix.fold-leaffish.ts.net' /etc/docker/daemon.json",
        ],
        "needs_vault": False,
    },
    "tinyproxy_setup": {
        "free_disk_space": False,
        "extra_vars": {},
        "verification_commands": [
            "systemctl is-active tinyproxy",
            "curl -sf -o /dev/null -x http://127.0.0.1:8888 https://github.com",
        ],
        "needs_vault": False,
    },
    "fio_devel": {
        "free_disk_space": False,
        "extra_vars": {
            "username": "runner",
            "fio_devel_fio_force": False,
            "fio_devel_fio_stuff_force": False,
        },
        "verification_commands": [
            "ls -la /opt/fio/fio || true",
        ],
        "needs_vault": False,
    },
    "kernel_setup": {
        "free_disk_space": False,
        "extra_vars": {
            "username": "runner",
            "kernel_setup_force": False,
            "kernel_setup_tools_force": False,
        },
        "verification_commands": [
            "ls -la ~/Projects/kernel-scripts || true",
            "pahole --version || true",
        ],
        "needs_vault": False,
    },
    "qemu_setup": {
        "free_disk_space": False,
        "extra_vars": {
            "qemu_setup_force": False,
        },
        "verification_commands": [
            "qemu-system-x86_64 --version || true",
            "virsh --version || true",
        ],
        "needs_vault": False,
        "workflow_dispatch_only": True,
    },
    "vm_create": {
        "free_disk_space": False,
        "extra_vars": {},
        "verification_commands": [
            "virsh list --all || true",
        ],
        "needs_vault": False,
        "workflow_dispatch_only": True,
    },
}

# Roles in this list only run on workflow_dispatch (manual); they do not
# run on pull_request or push. Use for flaky or environment-specific tests.
WORKFLOW_DISPATCH_ONLY_ROLES: List[str] = []  # e.g. ["nvmeof_setup"]

# Default configuration for roles without specific config
DEFAULT_CONFIG = {
    "ubuntu_versions": ["24.04", "26.04"],
    "free_disk_space": False,
    "extra_vars": {},
    "verification_commands": [],
    "needs_vault": False,
    "workflow_dispatch_only": False,
}


def vault_check_job_lines() -> List[str]:
    """Return a notice job that informs fork-PR/dependabot authors that vault tests were skipped.

    Vault test jobs are guarded with VAULT_JOB_GUARD so they skip cleanly on
    fork PRs and dependabot PRs (GitHub withholds repo secrets from those runs).
    This companion job runs *only* for those PRs and emits a ::notice:: so the
    contributor knows why the vault tests are absent, without blocking the PR.
    """
    return [
        "  vault-tests-skipped-notice:",
        "    name: Vault tests skipped (fork PR)",
        "    runs-on: ubuntu-24.04",
        "    if: >-",
        "      github.event_name == 'pull_request' &&",
        "      (github.event.pull_request.head.repo.full_name != github.repository ||",
        "       github.actor == 'dependabot[bot]')",
        "    steps:",
        "      - name: Explain why vault tests did not run",
        "        run: |",
        '          echo "::notice::Vault-dependent tests are skipped for fork PRs because"',
        '          echo "::notice::GitHub does not share repository secrets with forks."',
        '          echo "::notice::A maintainer will re-run these tests after merging."',
        "",
    ]


def find_roles_with_tests(roles_dir: Path) -> List[str]:
    """Find all roles that have a tests directory."""
    roles = []
    for role_path in roles_dir.iterdir():
        if role_path.is_dir() and (role_path / "tests").exists():
            roles.append(role_path.name)
    return sorted(roles)


def generate_workflow_yaml(role_name: str, config: Dict) -> str:
    """Generate a GitHub Actions workflow YAML string for a role."""

    ubuntu_versions = config.get("ubuntu_versions", ["24.04"])
    use_matrix = len(ubuntu_versions) > 1
    dispatch_only = (
        role_name in WORKFLOW_DISPATCH_ONLY_ROLES
        or config.get("workflow_dispatch_only", False)
    )

    # Header and triggers: dispatch-only workflows run only on manual run
    lines = [
        f"name: batesste-ansible - {role_name} CI",
        "'on':",
        "  workflow_dispatch: {}",
    ]
    if not dispatch_only:
        lines.extend([
            "  pull_request:",
            "    branches:",
            "      - main",
            "    paths:",
            f"      - roles/{role_name}/**",
            f"      - .github/workflows/batesste-ansible-{role_name}-ci.yml",
            "      - requirements.txt",
            "      - requirements.yml",
        ])
    needs_vault = config.get("needs_vault", False)
    lines.extend(["", "jobs:"])
    if needs_vault:
        lines.extend(vault_check_job_lines())
    lines.append(f"  {role_name}-test:")
    if needs_vault:
        lines.append(f"    if: {VAULT_JOB_GUARD}")

    # Add matrix or single runner
    if use_matrix:
        lines.append("    strategy:")
        lines.append("      matrix:")
        lines.append("        runs-on:")
        for version in ubuntu_versions:
            lines.append(f"          - ubuntu-{version}")
        lines.append("    runs-on: ${{ matrix.runs-on }}")
    else:
        lines.append(f"    runs-on: ubuntu-{ubuntu_versions[0]}")

    lines.append("    steps:")

    # Add free disk space step if needed
    if config.get("free_disk_space", False):
        lines.extend([
            "      - name: Free Disk Space (Ubuntu)",
            "        uses: jlumbroso/free-disk-space@v2.0.0",
        ])

    # Standard setup steps
    lines.extend([
        "      - name: Checkout code",
        "        uses: actions/checkout@v7.0.1",
        "",
        "      - name: Install pip packages",
        "        run: python3 -m pip install -r requirements.txt",
        "",
        "      - name: Run ansible-galaxy to install collections",
        "        run: ansible-galaxy collection install -r requirements.yml",
        "",
        "      - name: Build and install the collection locally",
        "        run: |",
        "          ansible-galaxy collection build --force",
        "          ansible-galaxy collection install sbates130272-batesste-*.tar.gz --force",
        "",
        "      - name: Create an SSH keypair",
        '        run: mkdir -p .ssh && ssh-keygen -b 2048 -t rsa -f ~/.ssh/id_rsa -q -N ""',
        "",
        "      - name: Create a GNU PGP folder",
        "        run: mkdir -p .gnupg",
        "",
    ])

    # Hold snap-transitional packages to avoid flaky snap store
    # failures during apt dist-upgrade in CI.
    if config.get("hold_snap_packages", False):
        lines.extend([
            "      - name: Hold snap-transitional packages",
            "        run: |",
            "          sudo apt-mark hold firefox || true",
            "          sudo apt-mark showhold",
            "",
        ])

    # Create hosts file
    hosts_content = {
        "all": {
            "hosts": {
                "localhost": {
                    "ansible_connection": "local",
                    "ansible_user": "runner",
                }
            }
        }
    }
    hosts_content["all"]["hosts"]["localhost"].update(config.get("extra_vars", {}))
    hosts_yaml = yaml.dump(hosts_content, default_flow_style=False, sort_keys=False)

    lines.extend([
        "      - name: Write hosts-ci file",
        "        uses: DamianReeves/write-file-action@v1.3",
        "        with:",
        f"          path: ./roles/{role_name}/hosts-ci",
        "          write-mode: overwrite",
        "          contents: |",
    ])

    # Add hosts content with proper indentation
    for line in hosts_yaml.splitlines():
        lines.append(f"            {line}")

    lines.append("")

    # Run test playbook (vault: bash process substitution reads secret from env)
    run_cmd = "ansible-playbook -v -i hosts-ci ./tests/test.yml"
    if config.get("needs_vault", False):
        run_cmd += (
            " --vault-password-file <(printf '%s\\n' \"$ANSIBLE_VAULT_PASSWORD\")"
        )
    lines.extend([
        "      - name: Run the test playbook against the local runner",
        f"        run: {run_cmd}",
        f"        working-directory: ./roles/{role_name}",
    ])
    lines.extend([
        "        env:",
        "          ANSIBLE_ROLES_PATH: ${{ github.workspace }}/roles",
        "          ANSIBLE_COLLECTIONS_PATH: ${{ github.workspace }}/collections:~/.ansible/collections",
    ])

    if config.get("needs_vault", False):
        lines.extend([
            "          ANSIBLE_VAULT_PASSWORD: ${{ secrets.ANSIBLE_VAULT_PASSWORD }}",
        ])

    # Add GitHub token if needed
    if config.get("needs_github_token", False):
        lines.append("          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}")

    # Add verification commands if any
    if config.get("verification_commands"):
        lines.extend([
            "",
            f"      - name: Verify {role_name} installation",
            "        run: |",
        ])
        for cmd in config["verification_commands"]:
            lines.append(f"          {cmd}")

    # Emit extra jobs (same boilerplate, different hosts-ci vars)
    for extra_job in config.get("extra_jobs", []):
        suffix = extra_job["name_suffix"]
        job_id = f"{role_name}-{suffix}-test"
        lines.extend([
            "",
            f"  {job_id}:",
            f"    runs-on: ubuntu-{ubuntu_versions[0]}",
            "    steps:",
        ])
        if config.get("free_disk_space", False):
            lines.extend([
                "      - name: Free Disk Space (Ubuntu)",
                "        uses: jlumbroso/free-disk-space@v2.0.0",
            ])
        lines.extend([
            "      - name: Checkout code",
            "        uses: actions/checkout@v7.0.1",
            "",
            "      - name: Install pip packages",
            "        run: python3 -m pip install -r requirements.txt",
            "",
            "      - name: Run ansible-galaxy to install collections",
            "        run: ansible-galaxy collection install -r requirements.yml",
            "",
            "      - name: Build and install the collection locally",
            "        run: |",
            "          ansible-galaxy collection build --force",
            "          ansible-galaxy collection install sbates130272-batesste-*.tar.gz --force",
            "",
            "      - name: Create an SSH keypair",
            '        run: mkdir -p .ssh && ssh-keygen -b 2048 -t rsa -f ~/.ssh/id_rsa -q -N ""',
            "",
            "      - name: Create a GNU PGP folder",
            "        run: mkdir -p .gnupg",
            "",
        ])
        extra_hosts = {
            "all": {
                "hosts": {
                    "localhost": {
                        "ansible_connection": "local",
                        "ansible_user": "runner",
                    }
                }
            }
        }
        extra_hosts["all"]["hosts"]["localhost"].update(extra_job.get("extra_vars", {}))
        extra_hosts_yaml = yaml.dump(extra_hosts, default_flow_style=False, sort_keys=False)
        lines.extend([
            "      - name: Write hosts-ci file",
            "        uses: DamianReeves/write-file-action@v1.3",
            "        with:",
            f"          path: ./roles/{role_name}/hosts-ci",
            "          write-mode: overwrite",
            "          contents: |",
        ])
        for line in extra_hosts_yaml.splitlines():
            lines.append(f"            {line}")
        lines.extend([
            "",
            "      - name: Run the test playbook against the local runner",
            "        run: ansible-playbook -v -i hosts-ci ./tests/test.yml",
            f"        working-directory: ./roles/{role_name}",
            "        env:",
            "          ANSIBLE_ROLES_PATH: ${{ github.workspace }}/roles",
            "          ANSIBLE_COLLECTIONS_PATH: ${{ github.workspace }}/collections:~/.ansible/collections",
        ])
        if extra_job.get("verification_commands"):
            lines.extend([
                "",
                f"      - name: Verify {role_name} {suffix} installation",
                "        run: |",
            ])
            for cmd in extra_job["verification_commands"]:
                lines.append(f"          {cmd}")

    # Emit raw YAML jobs verbatim — for jobs that need container:, compose
    # stacks, or other structures the template loop cannot express.
    for raw_job_name, raw_job_yaml in config.get("raw_yaml_jobs", {}).items():
        lines.append("")
        lines.append(f"  {raw_job_name}:")
        for raw_line in raw_job_yaml.splitlines():
            lines.append(f"    {raw_line}")

    return "\n".join(lines) + "\n"


def generate_workflow(role_name: str, config: Dict) -> Dict:
    """Generate a GitHub Actions workflow configuration for a role."""

    workflow = {
        "name": f"{role_name} CI",
        "on": {
            "workflow_dispatch": None,
            "pull_request": {
                "branches": ["main"],
                "paths": [
                    f"roles/{role_name}/**",
                    ".github/workflows/**",
                    "requirements.txt",
                    "requirements.yml",
                ],
            },
            "push": {
                "branches": ["main"],
                "paths": [
                    f"roles/{role_name}/**",
                ],
            },
        },
        "jobs": {
            f"{role_name}-test": {
                "runs-on": f"ubuntu-{config['ubuntu_versions'][0]}",
                "steps": []
            }
        }
    }

    steps = workflow["jobs"][f"{role_name}-test"]["steps"]

    # Add free disk space step if needed
    if config.get("free_disk_space", False):
        steps.append({
            "name": "Free Disk Space (Ubuntu)",
            "uses": "jlumbroso/free-disk-space@v2.0.0"
        })

    # Standard setup steps
    steps.extend([
        {
            "name": "Checkout code",
            "uses": "actions/checkout@v7.0.1"
        },
        {
            "name": "Install pip packages",
            "run": "python3 -m pip install -r requirements.txt"
        },
        {
            "name": "Run ansible-galaxy to install collections",
            "run": "ansible-galaxy collection install -r requirements.yml"
        },
        {
            "name": "Create an SSH keypair",
            "run": 'mkdir -p .ssh && ssh-keygen -b 2048 -t rsa -f ~/.ssh/id_rsa -q -N ""'
        },
        {
            "name": "Create a GNU PGP folder",
            "run": "mkdir -p .gnupg"
        },
    ])

    # Create hosts file
    hosts_content = {
        "all": {
            "hosts": {
                "localhost": {
                    "ansible_connection": "local",
                    "ansible_user": "runner",
                }
            }
        }
    }

    # Add extra vars to localhost
    hosts_content["all"]["hosts"]["localhost"].update(config.get("extra_vars", {}))

    steps.append({
        "name": "Write hosts-ci file",
        "uses": "DamianReeves/write-file-action@v1.3",
        "with": {
            "path": f"./roles/{role_name}/hosts-ci",
            "write-mode": "overwrite",
            "contents": yaml.dump(hosts_content, default_flow_style=False)
        }
    })

    # Run test playbook (vault: bash process substitution reads secret from env)
    run_cmd = "ansible-playbook -v -i hosts-ci ./tests/test.yml"
    if config.get("needs_vault", False):
        run_cmd += (
            " --vault-password-file <(printf '%s\\n' \"$ANSIBLE_VAULT_PASSWORD\")"
        )
    run_test_step = {
        "name": "Run the test playbook against the local runner",
        "run": run_cmd,
        "working-directory": f"./roles/{role_name}",
        "env": {
            "ANSIBLE_ROLES_PATH": "${{ github.workspace }}/roles",
            "ANSIBLE_COLLECTIONS_PATH": "${{ github.workspace }}/collections:~/.ansible/collections",
        }
    }

    if config.get("needs_vault", False):
        run_test_step["env"]["ANSIBLE_VAULT_PASSWORD"] = (
            "${{ secrets.ANSIBLE_VAULT_PASSWORD }}"
        )

    steps.append(run_test_step)

    # Add verification commands if any
    if config.get("verification_commands"):
        steps.append({
            "name": f"Verify {role_name} installation",
            "run": "\\n".join(config["verification_commands"])
        })

    # Add matrix strategy if multiple Ubuntu versions
    if len(config.get("ubuntu_versions", [])) > 1:
        workflow["jobs"][f"{role_name}-test"]["strategy"] = {
            "matrix": {
                "runs-on": [f"ubuntu-{v}" for v in config["ubuntu_versions"]]
            }
        }
        workflow["jobs"][f"{role_name}-test"]["runs-on"] = "${{ matrix.runs-on }}"

    return workflow


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent
    default_workflows = script_dir / "workflows"

    parser = argparse.ArgumentParser(
        description="Generate GitHub Actions workflow files for each "
        "Ansible role with tests."
    )
    parser.add_argument(
        "--roles-dir",
        type=Path,
        default=None,
        help="Directory containing Ansible roles (default: <repo>/roles)",
    )
    parser.add_argument(
        "--workflows-dir",
        type=Path,
        default=None,
        help="Directory to write workflow files (default: .github/workflows)",
    )
    parser.add_argument(
        "-n",
        "--dry-run",
        action="store_true",
        help="Do not write files; only list roles and output paths",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Verbose output",
    )
    parser.add_argument(
        "--ubuntu-versions",
        nargs="+",
        metavar="VERSION",
        default=None,
        help="Ubuntu versions for workflow matrix (e.g. 24.04 26.04). "
        "Overrides DEFAULT_CONFIG and ROLE_CONFIGS for this run.",
    )
    args = parser.parse_args()

    if args.roles_dir is None:
        args.roles_dir = repo_root / "roles"
    if args.workflows_dir is None:
        args.workflows_dir = default_workflows

    return args


def main() -> None:
    """Main function to generate all workflow files."""
    args = parse_args()
    roles_dir = args.roles_dir
    workflows_dir = args.workflows_dir

    if args.verbose:
        print(f"Roles directory: {roles_dir}")
        print(f"Workflows directory: {workflows_dir}")
        if args.ubuntu_versions is not None:
            print(f"Ubuntu versions (override): {args.ubuntu_versions}")

    print("Scanning for roles with tests...")
    roles = find_roles_with_tests(roles_dir)

    if not roles:
        print("No roles with tests found!")
        return

    print(f"Found {len(roles)} roles with tests: {', '.join(roles)}")

    if args.dry_run:
        print("\nDry run; would generate:")
        for role_name in roles:
            print(f"  {workflows_dir / f'{role_name}-ci.yml'}")
        return

    workflows_dir.mkdir(parents=True, exist_ok=True)

    for role_name in roles:
        config = {**DEFAULT_CONFIG, **ROLE_CONFIGS.get(role_name, {})}
        if args.ubuntu_versions is not None:
            config = {**config, "ubuntu_versions": args.ubuntu_versions}
        workflow_content = generate_workflow_yaml(role_name, config)

        workflow_file = workflows_dir / f"batesste-ansible-{role_name}-ci.yml"
        print(f"Generating {workflow_file}...")

        with open(workflow_file, "w") as f:
            f.write("# AUTO-GENERATED FILE - DO NOT EDIT MANUALLY\n")
            f.write(f"# Generated by generate-workflows.py for role: {role_name}\n")
            f.write("# To regenerate: python3 .github/generate-workflows.py\n\n")
            f.write(workflow_content)

        print(f"  ✓ Created {workflow_file}")

        # Emit any standalone workflow files defined for this role.
        for suffix, raw_yaml in config.get("raw_workflow_files", {}).items():
            extra_file = workflows_dir / f"batesste-ansible-{role_name}-{suffix}-ci.yml"
            print(f"Generating {extra_file}...")
            with open(extra_file, "w") as f:
                f.write("# AUTO-GENERATED FILE - DO NOT EDIT MANUALLY\n")
                f.write(f"# Generated by generate-workflows.py for role: {role_name} ({suffix})\n")
                f.write("# To regenerate: python3 .github/generate-workflows.py\n\n")
                f.write(raw_yaml.replace("QEMU_MINIMAL_REF_PLACEHOLDER", QEMU_MINIMAL_REF))
                if not raw_yaml.endswith("\n"):
                    f.write("\n")
            print(f"  ✓ Created {extra_file}")

    print(f"\nGenerated {len(roles)} workflow files successfully!")
    print(f"\nWorkflow files created in: {workflows_dir}")


if __name__ == "__main__":
    main()
