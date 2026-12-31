#!/bin/sh
bb=/bin/busybox; export PATH=/bin
fail(){ $bb echo "P244_FAIL:$*"; $bb sync; $bb poweroff -f; }
$bb mount -t proc proc /proc || fail proc
$bb mount -t sysfs sysfs /sys || fail sys
$bb mount -t devtmpfs devtmpfs /dev || fail dev
for m in af_alg algif_hash virtio_blk crc32c_generic crc16 mbcache jbd2 ext4; do [ ! -f /mods/$m.ko ] || $bb insmod /mods/$m.ko || fail "$m"; done
$bb mount -t ext4 /dev/vda /db || fail disk
$bb chown -R 0:0 /db/cases; $bb chmod -R go-rwx /db/cases
$bb mkdir -p /stages; $bb chmod 700 /stages
old=552debac8f0bdba0f5fa82ae0f0cd70c3c5fe859afbd81c1273a4e9c67abb1e0
new=48af117c9346fcb37f5f9ad877d2dfa8392d0f20ba7ef808d0b06447cc465179
/lab/full/burhan-db doctor "$old" || fail doctor-old
/lab/rc111/burhan-db doctor "$new" || fail doctor-new
/lab/write230 /lab/full "$old" /lab/rc111 "$new" || fail write
/lab/full/burhan-db doctor "$old" || fail doctor-old-after
/lab/rc111/burhan-db doctor "$new" || fail doctor-new-after
$bb echo P244_GUEST_PASS
$bb sync; $bb poweroff -f
