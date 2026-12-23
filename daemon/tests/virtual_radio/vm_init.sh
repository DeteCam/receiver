#!/bin/sh
# First program of the virtual machine of run_in_vm.sh: shows it the files of the real computer and starts the job.
export PATH=/bin
mount -t proc proc /proc
mount -t sysfs sys /sys
mount -t devtmpfs dev /dev
ln -s /proc/self/fd /dev/fd
for module in /modules/*.ko; do insmod "$module"; done

mount -t 9p -o trans=virtio,version=9p2000.L,ro,msize=512000,cache=loose host /host
mount -t tmpfs tmpfs /writes
mkdir /writes/files /writes/work
mount -t overlay -o lowerdir=/host,upperdir=/writes/files,workdir=/writes/work overlay /root
for folder in proc sys dev; do mount -o bind /$folder /root/$folder; done
mount -t tmpfs tmpfs /root/run
mount -t tmpfs tmpfs /root/tmp

option() { sed -n "s/.*\b$1=\([^ ]*\).*/\1/p" /proc/cmdline; }
mkdir -p /root/lib/modules
mount -o bind "/root$(option modules)" /root/lib/modules

# The kernel fetches a module that it needs with a program, which it looks for outside of the files of the real computer
printf '#!/bin/sh\nexec chroot /root /sbin/modprobe "$@"\n' > /bin/modprobe
chmod +x /bin/modprobe
echo /bin/modprobe > /proc/sys/kernel/modprobe

chroot /root /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root LC_ALL=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 \
    PYTHON="$(option python)" "$(option job)" $(option tests | sed 's/,/ /g')
echo "JOB ENDED WITH $?"
poweroff -f
