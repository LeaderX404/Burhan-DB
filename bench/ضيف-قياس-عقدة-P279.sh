#!/bin/sh
export PATH=/bin:/usr/bin
bb=/bin/busybox
die(){ $bb echo "P279_FAIL:$*"; $bb sync; $bb poweroff -f; }
$bb mount -t proc proc /proc || die proc
$bb mount -t sysfs sysfs /sys || die sys
$bb mount -t devtmpfs devtmpfs /dev || die dev
for m in af_alg algif_hash virtio_blk crc32c_generic crc16 mbcache jbd2 ext4; do [ ! -f /mods/$m.ko ] || $bb insmod /mods/$m.ko || die "$m"; done
$bb mount -t ext4 /dev/vda /matched || die matched
$bb mount -t ext4 /dev/vdb /fixture || die fixture
order=
for word in $($bb cat /proc/cmdline); do case "$word" in p279order=*) order=${word#*=};; esac; done
oldm=a931009ce1f66e879365fbb8b5cda7e7d1cf97004bf0184a068f3d1f8ac2ba36
pinm=7fb9710e83b8e580d3ec5842ff07d41eb7d2942dc6a968d8fc3c52f5f197c953
oldf=133958bfc7336998ae4fd14846e6793e1696e3734bbcfdc91a729fd93eb34557
pinf=74cf0b397c281037e849e5be54ec7ef6b7988a2e72cea1dca0d60cc4991b2aba
/lab/publisher نشر-جيل /matched/tree /matched/out "$oldm" "$pinm" 0 | $bb grep -qx "$pinm" || die matched-generation
/lab/publisher نشر-جيل /fixture/tree /fixture/out "$oldf" "$pinf" 0 | $bb grep -qx "$pinf" || die fixture-generation
run_arm(){
    label=$1; mode=$2
    $bb echo "ARM_BEGIN:$label:$mode"
    while read -r family ordinal lv id off digest filename expected rawsize pilot; do
        if [ "$family" = medium ]; then dir=/matched; old="$oldm"; pin="$pinm"; else dir=/fixture; old="$oldf"; pin="$pinf"; fi
        if [ "$mode" = strict ]; then
            elapsed=$(/lab/timer "/lab/expected/$expected" /lab/reader مرجع-عقدة "$dir/tree" "$old" "$lv" "$id" "$off" "$digest") || die "$family:$ordinal:strict"
        else
            gen="$dir/out/generation-$pin"
            elapsed=$(/lab/timer "/lab/expected/$expected" /lab/reader قراءة-قرصية "$gen/map.bci" "$gen/pack-$id.bci" "$dir/tree/$filename" "$old" "$pin" "$lv" "$id" "$off" "$digest") || die "$family:$ordinal:partial"
        fi
        $bb echo "$family,$ordinal,$lv,$id,$off,$rawsize,$pilot,$elapsed"
    done < /lab/samples
    $bb echo "ARM_END:$label:$mode"
}
case "$order" in
    A) run_arm a1 strict; run_arm a2 partial; run_arm a3 partial; run_arm a4 strict;;
    B) run_arm b1 partial; run_arm b2 strict; run_arm b3 strict; run_arm b4 partial;;
    *) die order;;
esac
$bb echo P279_CONTROL_PASS
$bb sync; $bb poweroff -f
