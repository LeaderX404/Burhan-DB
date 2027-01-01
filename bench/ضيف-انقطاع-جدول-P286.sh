#!/bin/sh
# Isolated guest. Host kills QEMU upon the controlled marker, not guest poweroff.
export PATH=/bin:/usr/bin
bb=/bin/busybox
die(){ $bb echo "P286_FAIL:$*"; $bb sync; $bb poweroff -f; }
$bb mount -t proc proc /proc || die proc
$bb mount -t sysfs sysfs /sys || die sys
$bb mount -t devtmpfs devtmpfs /dev || die dev
for m in af_alg algif_hash virtio_blk crc32c_generic crc16 mbcache jbd2 ext4; do [ ! -f /mods/$m.ko ] || $bb insmod /mods/$m.ko || die "$m"; done
$bb mount -t ext4 /dev/vda /disk || die ext4
mode=; stage=
for word in $($bb cat /proc/cmdline); do
    case "$word" in p286mode=*) mode=${word#*=};; p286stage=*) stage=${word#*=};; esac
done
old=$($bb cat /lab/old); pin=$($bb cat /lab/new)
gen="/disk/out/witness-generation-$pin"
if [ "$mode" = setup ]; then
    $bb chown -R 0:0 /disk/tree /disk/out || die chown
    $bb chmod 700 /disk/tree /disk/out || die chmod
    $bb chmod 600 /disk/tree/* || die chmod-files
    (cd /disk/tree && $bb sha256sum -c /lab/source.sha256 >/dev/null) || die source
    $bb sync; $bb echo P286_SETUP_PASS; $bb poweroff -f
fi
(cd /disk/tree && $bb sha256sum -c /lab/source.sha256 >/dev/null) || die source-before
if [ "$mode" = cut ]; then
    /lab/publisher نشر-جدول /disk/tree /disk/out "$old" "$pin" "$stage" > /tmp/ack 2>/tmp/error
    status=$?
    [ "$status" = 137 ] || die "cut-status:$status"
    [ ! -s /tmp/ack ] || die early-ack
    visible=0
    if [ -d "$gen" ]; then visible=1; fi
    if [ "$stage" -le 5 ]; then [ "$visible" = 0 ] || die early-visible; else [ "$visible" = 1 ] || die rename-missing; fi
    $bb echo "P286_CUT_READY:$stage:$visible"
    # Deliberately never sync or unmount after the marker.
    while :; do $bb sleep 1; done
fi
[ "$mode" = recover ] || die mode
verify_gen(){
    [ -d "$gen" ] || die missing-generation
    (cd "$gen" && $bb sha256sum -c /lab/generation.sha256 >/dev/null) || die generation-files
    actual=$($bb find "$gen" -maxdepth 1 -type f | $bb wc -l)
    expected=$($bb wc -l < /lab/generation.sha256)
    [ "$actual" = "$expected" ] || die generation-count
}
before=0
if [ -d "$gen" ]; then before=1; verify_gen; fi
if [ "$stage" -le 5 ]; then [ "$before" = 0 ] || die uncommitted-visible; fi
if [ "$stage" = 7 ]; then [ "$before" = 1 ] || die synced-generation-lost; fi
/lab/publisher نشر-جدول /disk/tree /disk/out "$old" "$pin" 0 > /tmp/ack || die retry
[ "$($bb cat /tmp/ack)" = "$pin" ] || die retry-ack
verify_gen
inode=$($bb stat -c %i "$gen")
/lab/publisher نشر-جدول /disk/tree /disk/out "$old" "$pin" 0 > /tmp/ack2 || die retry-again
[ "$($bb cat /tmp/ack2)" = "$pin" ] && [ "$($bb stat -c %i "$gen")" = "$inode" ] || die retry-stability
verify_gen
cases=0
while read -r level id offset digest filename expected; do
    /lab/reader مرجع-عقدة /disk/tree "$old" "$level" "$id" "$offset" "$digest" > /tmp/old || die old-read
    /lab/reader قراءة-جدول "$gen/map.bcw" "$gen/pack-$id.bcw" "/disk/tree/$filename" "$old" "$pin" "$level" "$id" "$offset" "$digest" > /tmp/new || die new-read
    $bb cmp /tmp/old /tmp/new || die mismatch
    x=$($bb sha256sum /tmp/new); x=${x%% *}
    [ "$x" = "$expected" ] || die node-sha
    cases=$((cases+1))
done < /lab/samples
[ "$cases" -gt 0 ] || die no-samples
(cd /disk/tree && $bb sha256sum -c /lab/source.sha256 >/dev/null) || die source-after
$bb echo "P286_RECOVER_PASS:$stage:$before:$cases"
$bb sync; $bb poweroff -f
