#!/bin/sh
export PATH=/bin
bb=/bin/busybox
$bb chmod 755 /
die(){ $bb echo "P339_FAIL:$*"; $bb poweroff -f; }
$bb mount -t proc proc /proc || die proc
$bb mount -t sysfs sysfs /sys || die sys
$bb mount -t devtmpfs devtmpfs /dev || die dev
for m in af_alg algif_hash virtio_blk crc32c_generic crc16 mbcache jbd2 ext4; do [ ! -f /mods/$m.ko ] || $bb insmod /mods/$m.ko || die "$m"; done
$bb mount -t ext4 /dev/vda /db || die disk
$bb chown -R 0:0 /db/store; $bb chmod 700 /db/store
$bb mkdir -m700 /stages || die stages
$bb mkdir -p /tmp
pin=352a8df018001d1e4f293e98ad169a9173f340133bbf6f0fa42e39f575461508
old=4ebbc30d4c2287289ea2040a22262e5aa3ce7ef201393de31cb410c6a3e49f3d
new=1764d220f61549fc56841889bf2981ce45a7ddc942898b3c0e1c2d04d77f5985
mode=; phase=
for arg in $($bb cat /proc/cmdline); do
 case "$arg" in p339mode=*) mode=${arg#*=};; p339phase=*) phase=${arg#*=};; esac
done
case "$phase" in 6|7|8|9) ;; *) die phase;; esac
pkg=/lab/full; engine=/lab/candidate; db=/db/store; request=/lab/request.json
head(){ $bb sha256sum "$db/source/head.bws" | $bb cut -d' ' -f1; }
verify(){ [ "$("$pkg/burhan-db" verify "$pin" "$db" "$1")" = "$1" ] || die "verify:$1"; }
published(){
 (cd "$db" && $bb find source gens -type f | $bb sort | while IFS= read -r f; do $bb sha256sum "$f"; done)
}
"$pkg/burhan-db" doctor "$pin" || die doctor
if [ "$mode" = cut ]; then
 [ "$(head)" = "$old" ] || die old
 verify "$old"
 "$engine/index" التزم8-محلي-استباق "$db/source" "$db/objects" "$db/tree" "$pkg/radix" "$old" "$pkg/logic" "$request" /stages/cut "$pkg/worker" "$pkg/delta-split" "$db/gens" "$phase" > /tmp/cut.out
 result=$?
 [ "$result" = 137 ] || die "exit:$result"
 [ ! -s /tmp/cut.out ] || die premature
 visible=$(head)
 case "$phase" in 6|7) [ "$visible" = "$old" ] || die visible-old;; 8|9) [ "$visible" = "$new" ] || die visible-new;; esac
 $bb echo "P339_CUT_READY:$phase:$visible"
 # Host terminates QEMU without guest sync or shutdown after this marker.
 while :; do $bb sleep 1; done
elif [ "$mode" = recover ]; then
 visible=$(head)
 case "$phase" in
 6|7) [ "$visible" = "$old" ] || die persisted-early;;
 8) [ "$visible" = "$old" ] || [ "$visible" = "$new" ] || die invalid-head;;
 9) [ "$visible" = "$new" ] || die lost-durable;;
 esac
 if [ "$visible" = "$new" ]; then
   recovered=$("$engine/index" استعد8-استباق "$db/source" "$db/objects" "$db/tree" "$pkg/radix" "$db/gens" "$old" "$pkg/logic" "$pkg/worker" "$pkg/delta-split" /lab/extractor /stages/recover) || die explicit-recover
   [ "$recovered" = "$new" ] || die recovered-head
 fi
 verify "$visible"
 "$engine/index" التزم8-محلي-استباق "$db/source" "$db/objects" "$db/tree" "$pkg/radix" "$visible" "$pkg/logic" "$request" /stages/retry "$pkg/worker" "$pkg/delta-split" "$db/gens" > /tmp/retry || die retry
 $bb cmp /tmp/retry /lab/receipt || die receipt
 verify "$new"
 published >/tmp/before
 "$engine/index" التزم8-محلي-استباق "$db/source" "$db/objects" "$db/tree" "$pkg/radix" "$new" "$pkg/logic" "$request" /stages/again "$pkg/worker" "$pkg/delta-split" "$db/gens" > /tmp/again || die again
 $bb cmp /tmp/again /lab/receipt || die repeated-receipt
 published >/tmp/after
 $bb cmp /tmp/before /tmp/after || die publication-changed
 verify "$new"
 "$pkg/burhan-db" doctor "$pin" || die doctor-after
 $bb echo "P339_RECOVER_PASS:$phase:$visible:$new:128:508"
 $bb sync; $bb poweroff -f
else
 die mode
fi
