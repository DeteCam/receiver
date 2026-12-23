#!/bin/bash
# Runs run_tests.sh in a small virtual machine, for computers whose own kernel has no hci_vhci.
#
#   ./run_in_vm.sh [test names]             PYTHON=... chooses another Python, KERNEL=... another Ubuntu kernel
#
# The machine boots a kernel from the Ubuntu archive. It sees the files of this computer, but what it writes is lost.
# Needs: qemu-system-x86, busybox-static, kmod, zstd, and everything that run_tests.sh needs except the module.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
kernel=${KERNEL:-$(apt-cache depends linux-image-generic | grep -oE '[0-9][0-9.]+-[0-9]+-generic' | head -n 1)}
cache=${XDG_CACHE_HOME:-$HOME/.cache}/detecam-bluetooth-vm/$kernel

fetch_kernel() {
    mkdir -p "$cache/debs" "$cache/root.part"
    (cd "$cache/debs" && apt-get download linux-{image-unsigned,modules,modules-extra}-"$kernel")
    for deb in "$cache"/debs/*.deb; do dpkg-deb -x "$deb" "$cache/root.part"; done
    depmod -b "$cache/root.part" "$kernel"
    mv "$cache/root.part" "$cache/root"
    rm -r "$cache/debs"
}

build_initrd() {
    local number=100 file
    mkdir -p "$cache/initrd"/{bin,modules,proc,sys,dev,host,writes,root}
    for module in 9pnet_virtio 9p overlay cmac algif_hash algif_skcipher hci_vhci; do
        modprobe -d "$cache/root" -S "$kernel" --show-depends "$module"
    done | awk '/^insmod/ && !seen[$2]++ {print $2}' | while read -r file; do
        number=$((number + 1))
        case $file in
            *.zst) zstd -dqf "$file" -o "$cache/initrd/modules/$number.ko" ;;
            *) cp "$file" "$cache/initrd/modules/$number.ko" ;;
        esac
    done
    cp "$(command -v busybox)" "$cache/initrd/bin/busybox"
    for tool in sh mount insmod chroot cat sed poweroff mkdir; do ln -sf busybox "$cache/initrd/bin/$tool"; done
    cp "$here/vm_init.sh" "$cache/initrd/init"
    chmod +x "$cache/initrd/init"
    (cd "$cache/initrd" && find . | busybox cpio -o -H newc 2>/dev/null | gzip -1) > "$cache/initrd.gz.part"
    mv "$cache/initrd.gz.part" "$cache/initrd.gz"
}

[ -e "$cache/root/boot/vmlinuz-$kernel" ] || fetch_kernel
[ "$cache/initrd.gz" -nt "$here/vm_init.sh" ] || build_initrd

python=$(command -v "${PYTHON:-python3}")
output=$(mktemp)
trap 'rm "$output"' EXIT
timeout 300 qemu-system-x86_64 -M q35 -cpu max -accel kvm -accel tcg,thread=multi -smp 2 -m 2048 \
    -nographic -no-reboot -nic none -kernel "$cache/root/boot/vmlinuz-$kernel" -initrd "$cache/initrd.gz" \
    -append "console=ttyS0 quiet panic=-1 job=$here/run_tests.sh python=$python tests=$(IFS=,; echo "$*")" \
    -virtfs "local,path=/,mount_tag=host,security_model=none,readonly=on,multidevs=remap" < /dev/null | tee "$output"
grep -q "^JOB ENDED WITH 0" "$output"
