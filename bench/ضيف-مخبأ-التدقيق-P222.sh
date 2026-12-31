#!/bin/sh
bb=/bin/busybox; export PATH=/bin
fail(){ $bb echo "P222_FAIL:$*"; $bb sync; $bb poweroff -f; }
$bb mount -t proc proc /proc || fail proc
$bb mount -t sysfs sysfs /sys || fail sys
$bb mount -t devtmpfs devtmpfs /dev || fail dev
for m in af_alg algif_hash virtio_blk crc32c_generic crc16 mbcache jbd2 ext4; do [ ! -f /mods/$m.ko ] || $bb insmod /mods/$m.ko || fail "$m"; done
$bb mount -t ext4 /dev/vda /db || fail disk
$bb chown -R 0:0 /db/cases; $bb chmod -R go-rwx /db/cases
$bb mkdir -p /stages; $bb chmod 700 /stages
/lab/full/burhan-db doctor 552debac8f0bdba0f5fa82ae0f0cd70c3c5fe859afbd81c1273a4e9c67abb1e0 || fail doctor
/lab/write222 /lab/full 552debac8f0bdba0f5fa82ae0f0cd70c3c5fe859afbd81c1273a4e9c67abb1e0 || fail write
/lab/full/burhan-db doctor 552debac8f0bdba0f5fa82ae0f0cd70c3c5fe859afbd81c1273a4e9c67abb1e0 || fail doctor-after
$bb echo P222_GUEST_PASS
$bb sync; $bb poweroff -f
