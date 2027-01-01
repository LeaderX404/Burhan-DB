#!/bin/sh
/bin/busybox su -p -s /bin/sh postgres -c "/usr/lib/postgresql/17/bin/psql -X -qAt -P pager=off -h /data/socket -p 55491 -d postgres -v ON_ERROR_STOP=1 -c 'SELECT version(); SELECT count(*),count(DISTINCT subject),min(id),max(id) FROM proof_observations; SHOW data_checksums; SHOW fsync; SHOW synchronous_commit; SHOW full_page_writes; SHOW jit;'"
