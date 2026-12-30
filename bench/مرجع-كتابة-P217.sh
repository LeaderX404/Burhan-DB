#!/bin/sh
exec /bin/busybox su -p -s /bin/sh postgres -c '/usr/lib/postgresql/17/bin/psql -X -qAt -P pager=off -h /data/socket -p 55491 -d postgres -v ON_ERROR_STOP=1 -f /tmp/p217.sql'
