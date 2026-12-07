#!/usr/bin/env bash
# Copyright (c) Stephen Bates. All rights reserved.
#
# SPDX-License-Identifier: Apache-2.0
#
# Remove old kernels and everything they leave behind: DKMS builds,
# versioned kernel packages, residual package config, module trees,
# header trees and initrds.
#
# apt autoremove alone does not manage this.  Headers installed by name
# (linux-headers-$(uname -r)) are marked manual and are never removed,
# and DKMS rebuilds every module for each kernel that still has headers,
# which puts module trees and initrds back for kernels whose image is
# already gone.
#
# Usage: kernel-cleanup.sh [-n] [-k KEEP]
#   -n       dry run: print what would be removed, change nothing
#   -k KEEP  number of newest installed kernels to keep (default 2);
#            the running kernel is always kept as well
#
# Every action is printed as a "remove: ..." line, so no such line
# means the host was already clean.

set -euo pipefail

DRY_RUN=0
KEEP=2
while getopts "nk:" opt; do
    case "$opt" in
        n) DRY_RUN=1 ;;
        k) KEEP="$OPTARG" ;;
        *) exit 2 ;;
    esac
done
[[ "$KEEP" =~ ^[1-9][0-9]*$ ]] || { echo "KEEP must be a positive integer" >&2; exit 2; }

export DEBIAN_FRONTEND=noninteractive LC_ALL=C

# An Ubuntu kernel ABI such as 7.0.0-48, and a release such as
# 7.0.0-48-generic.  Hand-built kernels (7.2.4-dmabuf-...) and the WSL
# kernel match neither, so nothing below ever touches them.
ABI_RE='[0-9]+\.[0-9]+\.[0-9]+-[0-9]+'
RELEASE_RE="${ABI_RE}-[a-z0-9]+"
# Versioned kernel packages, including flavoured ones such as
# linux-oem-6.17-headers-6.17.0-1032 and linux-main-modules-zfs-<release>.
PKG_RE="^linux-([a-z0-9.]+-)*(image|image-unsigned|modules(-[a-z0-9]+)*|headers|tools|cloud-tools)-(${ABI_RE})(-[a-z0-9]+)?\$"

RUNNING="$(uname -r)"

run() {
    echo "remove: $1"
    shift
    [[ "$DRY_RUN" -eq 1 ]] || "$@"
}

# Packages dpkg considers installed, in any state, including one whose
# postinst failed: that kernel may be the one the next boot uses.
installed_pkgs() {
    dpkg-query -W -f='${db:Status-Abbrev}\t${Package}\n' 'linux-*' 2>/dev/null |
        awk -F'\t' '$1 ~ /^.[^nc]/ {print $2}'
}

residual_pkgs() {
    dpkg-query -W -f='${db:Status-Abbrev}\t${Package}\n' 'linux-*' 2>/dev/null |
        awk -F'\t' '$1 ~ /^.c/ {print $2}'
}

abi_of() {
    [[ "$1" =~ $PKG_RE ]] && echo "${BASH_REMATCH[4]}"
}

mapfile -t PKGS < <(installed_pkgs | grep -E "$PKG_RE" || true)

# Releases to keep: the newest KEEP installed images, or the newest
# header sets on a host with no image at all (WSL), plus the running
# kernel.
releases_of() {
    printf '%s\n' "${PKGS[@]}" |
        sed -nE "s/^linux-($1)-(${RELEASE_RE})\$/\2/p" | sort -Vu
}
mapfile -t IMAGES < <(releases_of 'image|image-unsigned')
[[ "${#IMAGES[@]}" -gt 0 ]] || mapfile -t IMAGES < <(releases_of 'headers')

declare -A KEEP_RELEASE=() KEEP_ABI=()
KEEP_RELEASE["$RUNNING"]=1
for r in $(printf '%s\n' "${IMAGES[@]}" | tail -n "$KEEP"); do
    KEEP_RELEASE["$r"]=1
done
for r in "${!KEEP_RELEASE[@]}"; do
    [[ "$r" =~ ^(${ABI_RE})- ]] && KEEP_ABI["${BASH_REMATCH[1]}"]=1
done
echo "keep: $(printf '%s\n' "${!KEEP_RELEASE[@]}" | sort -V | paste -sd' ')"

# Plan the package removal before changing anything.  Versioned kernel
# packages for kernels that are not kept go, whatever their manual/auto
# mark.
PURGE=()
for p in "${PKGS[@]}"; do
    abi="$(abi_of "$p")"
    [[ -n "${KEEP_ABI[$abi]:-}" ]] || PURGE+=("$p")
done
if [[ "${#PURGE[@]}" -gt 0 ]]; then
    # Refuse if apt would take anything else with them, such as a
    # metapackage: that means the keep set is wrong for this host.
    sim="$(apt-get -s purge "${PURGE[@]}")" || {
        echo "error: apt cannot plan the removal of ${PURGE[*]}" >&2
        exit 1
    }
    extra="$(awk '$1 == "Purg" || $1 == "Remv" {print $2}' <<<"$sim" |
        grep -vxF -f <(printf '%s\n' "${PURGE[@]}") || true)"
    if [[ -n "$extra" ]]; then
        echo "error: purging old kernels would also remove: $(paste -sd' ' <<<"$extra")" >&2
        exit 1
    fi
fi

# 1. DKMS builds for kernels that are not kept.  Done before the
#    packages go, so the kernel prerm hook has nothing left to trip on.
if command -v dkms >/dev/null 2>&1 && [[ -d /var/lib/dkms ]]; then
    for d in /var/lib/dkms/*/*/*/; do
        [[ -d "$d" && ! -L "${d%/}" ]] || continue
        kver="$(basename "$d")"
        modver="$(basename "$(dirname "$d")")"
        mod="$(basename "$(dirname "$(dirname "$d")")")"
        [[ "$kver" =~ ^${RELEASE_RE}$ ]] || continue
        [[ -z "${KEEP_RELEASE[$kver]:-}" ]] || continue
        if [[ "$modver" == original_module ]]; then
            run "dkms saved original $mod module for $kver" rm -rf "${d%/}"
            continue
        fi
        run "dkms $mod/$modver for $kver" \
            dkms remove -m "$mod" -v "$modver" -k "$kver" || {
            echo "warning: dkms remove failed for $mod/$modver $kver, deleting the build tree" >&2
            rm -rf "${d%/}" "/var/lib/dkms/$mod/kernel-$kver-$(uname -m)"
        }
    done
fi

# 2. The packages planned above.
if [[ "${#PURGE[@]}" -gt 0 ]]; then
    run "packages ${PURGE[*]}" apt-get -y purge "${PURGE[@]}"
fi

# 3. Config left behind by kernel packages removed earlier.
mapfile -t RESIDUAL < <(residual_pkgs | grep -E "$PKG_RE" || true)
if [[ "${#RESIDUAL[@]}" -gt 0 ]]; then
    run "residual config of ${#RESIDUAL[@]} kernel packages" \
        dpkg --purge "${RESIDUAL[@]}"
fi

# dpkg records kernel files under /lib or /usr/lib depending on the
# release, and does not treat the two as the same path.
owned() {
    dpkg-query -S "$1" >/dev/null 2>&1 ||
        { [[ "$1" == /lib/* ]] && dpkg-query -S "/usr$1" >/dev/null 2>&1; }
}

# 4. Module trees no package owns.  A tree with a kernel image in /boot
#    belongs to a kernel installed outside dpkg, or in a dry run to one
#    of the packages above, and is left alone.
for d in /lib/modules/*/; do
    r="$(basename "$d")"
    [[ "$r" =~ ^${RELEASE_RE}$ && -z "${KEEP_RELEASE[$r]:-}" ]] || continue
    [[ ! -e "/boot/vmlinuz-$r" ]] || continue
    owned "/lib/modules/$r" || run "module tree /lib/modules/$r" rm -rf "/lib/modules/$r"
done

# 5. Header trees no package owns (DKMS build debris keeps them alive).
for d in /usr/src/linux-headers-*/; do
    [[ -d "$d" ]] || continue
    d="${d%/}"
    [[ "$(basename "$d")" =~ ^linux-headers-(${ABI_RE})(-[a-z0-9]+)?$ ]] || continue
    [[ -z "${KEEP_ABI[${BASH_REMATCH[1]}]:-}" ]] || continue
    owned "$d" || run "header tree $d" rm -rf "$d"
done

# 6. Initrds with no kernel image beside them.
for f in /boot/initrd.img-*; do
    [[ -f "$f" ]] || continue
    [[ "$(basename "$f")" =~ ^initrd\.img-(${RELEASE_RE})(\..*)?$ ]] || continue
    r="${BASH_REMATCH[1]}"
    [[ -z "${KEEP_RELEASE[$r]:-}" ]] || continue
    [[ -e "/boot/vmlinuz-$r" ]] || run "initrd $f" rm -f "$f"
done
