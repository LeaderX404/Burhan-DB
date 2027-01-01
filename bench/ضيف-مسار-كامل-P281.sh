#!/bin/sh
# Disposable synthetic guest; no networking. Every benchmark arm must exit zero.
export PATH=/bin:/usr/bin:/usr/lib/postgresql/17/bin
bb=/bin/busybox
die(){ $bb echo "P281_FAIL:$*"; $bb sync; $bb poweroff -f; }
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
$bb mkdir -m700 /burhan/p281-generation || die new-generation-dir
/lab/publisher نشر-جيل /burhan/db/tree /burhan/p281-generation a931009ce1f66e879365fbb8b5cda7e7d1cf97004bf0184a068f3d1f8ac2ba36 7fb9710e83b8e580d3ec5842ff07d41eb7d2942dc6a968d8fc3c52f5f197c953 0 >/tmp/generation-pin || die publish-generation
[ "$($bb cat /tmp/generation-pin)" = 7fb9710e83b8e580d3ec5842ff07d41eb7d2942dc6a968d8fc3c52f5f197c953 ] || die generation-pin
$bb echo GENERATION_PIN:"$($bb cat /tmp/generation-pin)"
$bb echo HEAD_BEGIN:"$head"
$bb mkdir -p /stages /tmp
$bb chmod 700 /stages
$bb chmod 1777 /tmp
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
order=""
for word in $($bb cat /proc/cmdline); do case "$word" in p281order=*) order=${word#*=};; esac; done
[ "$order" = a ] || [ "$order" = b ] || die order
if [ "$order" = a ]; then kinds="strict cold resident"; else kinds="resident cold strict"; fi
for kind in $kinds; do
 for round in r1 r2 r3 r4; do
  if [ "$round" = r1 ] || [ "$round" = r4 ]; then
   if [ "$order" = a ]; then packs="reference candidate"; else packs="candidate reference"; fi
  else
   if [ "$order" = a ]; then packs="candidate reference"; else packs="reference candidate"; fi
  fi
  for pack in $packs; do
   case "$kind" in
    strict) run_burhan "$round-strict-$pack" "$pack" 3 /lab/strict-cpu;;
    cold) run_burhan "$round-cold-$pack" "$pack" 1 /lab/cold-cpu;;
    resident) run_burhan "$round-resident-$pack" "$pack" 3 /lab/harness;;
   esac
  done
 done
done
[ "$($bb cat /burhan/HEAD)" = "$head" ] || die root-after
$bb echo HEAD_END:"$head"
$bb echo P281_CONTROL_PASS
$bb sync; $bb poweroff -f
