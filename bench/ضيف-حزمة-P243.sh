#!/bin/sh
# Disposable synthetic guest; no networking. Every benchmark arm must exit zero.
export PATH=/bin:/usr/bin:/usr/lib/postgresql/17/bin
bb=/bin/busybox
die(){ $bb echo "P243_FAIL:$*"; $bb sync; $bb poweroff -f; }
$bb mount -t proc proc /proc || die proc
$bb mount -t sysfs sysfs /sys || die sys
$bb mount -t devtmpfs devtmpfs /dev || die dev
$bb mkdir -p /dev/shm
$bb mount -t tmpfs tmpfs /dev/shm || die shm
$bb chmod 1777 /dev/shm
for m in af_alg algif_hash virtio_blk crc32c_generic crc16 mbcache jbd2 ext4; do [ ! -f /mods/$m.ko ] || $bb insmod /mods/$m.ko || die "$m"; done
$bb mount -t ext4 /dev/vda /data || die pg-disk
$bb mount -t ext4 /dev/vdb /burhan || die burhan-disk
$bb chown -R 0:0 /burhan/db
$bb chmod -R go-rwx /burhan/db
head=$($bb cat /burhan/HEAD)
[ "$head" = dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf ] || die root
$bb echo HEAD_BEGIN:"$head"
$bb mkdir -p /stages /data/socket /tmp
$bb chmod 700 /stages
$bb chmod 1777 /tmp
$bb chown 1000:1000 /data/socket
$bb chmod 700 /data/socket
/lab/latest-full/burhan-db doctor 48af117c9346fcb37f5f9ad877d2dfa8392d0f20ba7ef808d0b06447cc465179 || die doctor
/lab/relational /lab/latest-full/burhan-db 48af117c9346fcb37f5f9ad877d2dfa8392d0f20ba7ef808d0b06447cc465179 /burhan/db "$head" /stages/relational || die relational
/lab/latest-full/burhan-db doctor 48af117c9346fcb37f5f9ad877d2dfa8392d0f20ba7ef808d0b06447cc465179 || die doctor-after
for n in full compact; do
  dir=/lab/latest-$n; runner=$dir/burhan-db; pin=48af117c9346fcb37f5f9ad877d2dfa8392d0f20ba7ef808d0b06447cc465179
  if [ "$n" = compact ]; then runner=$dir/burhan-proof; pin=27349e1b6b35b609f65a66bc07b80146772e893f1472ae60cc8ca48f7f813e67; fi
  "$runner" doctor "$pin" || die proof-doctor
  for h in harness strict-harness; do
    stage=/stages/proof-$n-$h; $bb mkdir -m700 "$stage" || die proof-new-stage
    $bb echo PROOF_ARM_BEGIN:$n-$h
    /lab/$h "$dir/index" /burhan/db/source /burhan/db/objects /burhan/db/tree "$dir/radix" "$head" "$dir/bucket" "$stage" 256 "$runner" "$pin" /burhan/db 3 12 || die proof-$n-$h
    $bb echo PROOF_ARM_END:$n-$h
  done
done
[ "$($bb cat /burhan/HEAD)" = "$head" ] || die root-after
$bb echo HEAD_END:"$head"
$bb echo P243_GUEST_PASS
$bb sync; $bb poweroff -f
