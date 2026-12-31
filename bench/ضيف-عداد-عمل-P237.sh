#!/bin/sh
bb=/bin/busybox; export PATH=/bin
fail(){ $bb echo "P237_FAIL:$*"; $bb sync; $bb poweroff -f; }
$bb mount -t proc proc /proc || fail proc
$bb mount -t sysfs sysfs /sys || fail sys
$bb mount -t devtmpfs devtmpfs /dev || fail dev
for m in af_alg algif_hash virtio_blk crc32c_generic crc16 mbcache jbd2 ext4; do [ ! -f /mods/$m.ko ] || $bb insmod /mods/$m.ko || fail "$m"; done
$bb mount -t ext4 /dev/vda /db || fail disk
$bb chown -R 0:0 /db/cases; $bb chmod -R go-rwx /db/cases
$bb mkdir -p /stages; $bb chmod 700 /stages
old=552debac8f0bdba0f5fa82ae0f0cd70c3c5fe859afbd81c1273a4e9c67abb1e0
new=1ff7d25cc63f9c9ca2e7a3b878cfffb0bd296517c5ca91db3b865a7beb281ce7
/lab/full/burhan-db doctor "$old" || fail doctor-old
/lab/rc110/burhan-db doctor "$new" || fail doctor-new
/lab/write231 /lab/full "$old" /lab/rc110 "$new" || fail write
/lab/full/burhan-db doctor "$old" || fail doctor-old-after
/lab/rc110/burhan-db doctor "$new" || fail doctor-new-after
$bb echo P237_GUEST_PASS
$bb sync; $bb poweroff -f
