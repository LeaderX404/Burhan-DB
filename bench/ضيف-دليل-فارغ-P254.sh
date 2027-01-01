#!/bin/sh
# Disposable synthetic guest; no networking. Every benchmark arm must exit zero.
export PATH=/bin:/usr/bin:/usr/lib/postgresql/17/bin
bb=/bin/busybox
die(){ $bb echo "P254_FAIL:$*"; $bb sync; $bb poweroff -f; }
$bb mount -t proc proc /proc || die proc
$bb mount -t sysfs sysfs /sys || die sys
$bb mount -t devtmpfs devtmpfs /dev || die dev
$bb mkdir -p /dev/shm
$bb mount -t tmpfs tmpfs /dev/shm || die shm
$bb chmod 1777 /dev/shm
for m in af_alg algif_hash virtio_blk crc32c_generic crc16 mbcache jbd2 ext4; do [ ! -f /mods/$m.ko ] || $bb insmod /mods/$m.ko || die "$m"; done
$bb mount -t ext4 /dev/vda /burhan || die burhan-disk
$bb chown -R 0:0 /burhan/db
$bb chmod -R go-rwx /burhan/db
head=$($bb cat /burhan/HEAD)
[ "$head" = dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf ] || die root
$bb echo HEAD_BEGIN:"$head"
$bb mkdir -p /stages /tmp
$bb chmod 700 /stages
$bb chmod 1777 /tmp

tree=/burhan/db/tree
treehead=a931009ce1f66e879365fbb8b5cda7e7d1cf97004bf0184a068f3d1f8ac2ba36
fixture=/lab/fixture
fixturehead=133958bfc7336998ae4fd14846e6793e1696e3734bbcfdc91a729fd93eb34557
/lab/collision-reference "$fixture" "$fixturehead" || die collision-reference
/lab/collision-clean "$fixture" "$fixturehead" || die collision-clean
/lab/large-reference "$fixture" "$fixturehead" || die large-reference
/lab/large-clean "$fixture" "$fixturehead" || die large-clean
/lab/bounds "$tree" "$treehead" || die bounds
/lab/evict "$tree" "$treehead" || die evict
copy=/burhan/p254-disposable
[ ! -e "$copy" ] || die copy-exists
$bb cp -a "$tree" "$copy" || die copy
$bb printf P170-DISPOSABLE-COPY > "$copy/.p170-disposable-test-copy"
$bb chmod 600 "$copy/.p170-disposable-test-copy"
/lab/reauth "$copy" "$treehead" سليم || die clean-reauth
if /lab/reauth "$copy" "$treehead" فساد; then die corrupt-accepted; fi
$bb echo P254_DISPOSABLE_CORRUPT_REFUSED
$bb rm -rf "$copy" || die cleanup-copy
# Baseline and latest package pins pre-filled by assembly script.
run_burhan(){
 tag="$1"; pack="$2"; mode="$3"; harness="$4"
 path="/lab/$pack"
 pin=$($bb awk -v name="$pack" '$1==name {print $2}' /lab/PINS)
 observed=$($bb sha256sum "$path/manifest.sha256"); observed=${observed%% *}
 [ -n "$pin" ] && [ "$pin" = "$observed" ] || die pin
 runner="$path/burhan-db"; [ -x "$runner" ] || runner="$path/burhan-proof"
 "$runner" doctor "$pin" || die "$pack-doctor"
 stage="/stages/$tag"; $bb mkdir -m700 "$stage" || die new-stage
 $bb echo ARM_BEGIN:"$tag"
 "$harness" "$path/index" /burhan/db/source /burhan/db/objects /burhan/db/tree "$path/radix" "$head" "$path/bucket" "$stage" 256 "$runner" "$pin" /burhan/db "$mode" 48 || die "$tag"
 $bb echo ARM_END:"$tag"
 $bb rm -rf "$stage" || die stage-cleanup
}
run_case(){
 round="$1"; kind="$2"; pack="$3"
 m=3; h=/lab/harness
 if [ "$kind" = cold ]; then m=1; fi
 if [ "$kind" = strict ]; then h=/lab/strict-harness; fi
 run_burhan "$round-$kind-$pack" "$pack" "$m" "$h"
}
# Latin-square package order, with query-mode order varied as well.
for round in r1 r2 r3 r4; do
 if [ "$round" = r1 ] || [ "$round" = r4 ]; then packs="reference diagnostic"; else packs="diagnostic reference"; fi
 for pack in $packs; do run_case "$round" cold "$pack"; done
done
[ "$($bb cat /burhan/HEAD)" = "$head" ] || die root-after
$bb echo HEAD_END:"$head"
$bb echo P254_CONTROL_PASS
$bb sync; $bb poweroff -f
