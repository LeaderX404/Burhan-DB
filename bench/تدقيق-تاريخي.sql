CREATE TABLE audit_fact (
    rev bigint PRIMARY KEY,
    item integer NOT NULL,
    source integer NOT NULL CHECK (source BETWEEN 1 AND 4),
    code text NOT NULL CHECK (code IN ('A','B','N','E','U','R'))
);
COPY audit_fact FROM '/lab/events.tsv' WITH (FORMAT text, DELIMITER '|');
CREATE INDEX audit_lookup ON audit_fact (item, source, rev DESC) INCLUDE (code);
VACUUM (ANALYZE) audit_fact;

CREATE FUNCTION audit_answer(integer,bigint) RETURNS jsonb
STABLE LANGUAGE SQL AS $$
    WITH s AS (
      SELECT g.id, e.rev, e.code,
        CASE WHEN e.rev IS NULL OR e.code='R' THEN 'لا-بيانات'
             WHEN e.code='U' THEN 'غير-متاح' ELSE 'موجود' END AS status,
        CASE e.code WHEN 'A' THEN 'مؤكّد' WHEN 'B' THEN 'مخالف' WHEN 'E' THEN '' ELSE NULL END AS value
      FROM generate_series(1,4) AS g(id)
      LEFT JOIN LATERAL (
        SELECT e.rev, e.code FROM audit_fact AS e
        WHERE e.item=$1 AND e.source=g.id AND e.rev <= $2
        ORDER BY e.rev DESC LIMIT 1
      ) e ON true
    ), result AS (
      SELECT count(*) FILTER (WHERE status='موجود') AS found,
             count(DISTINCT code) FILTER (WHERE status='موجود') AS distinct_values,
             bool_or(status='غير-متاح') AS partial,
             max(value) FILTER (WHERE status='موجود') AS value,
             jsonb_agg(jsonb_build_object(
                'مصدر','s'||id,
                'مرجع',coalesce('حدث:'||rev,'طلب:'||$1||'@'||$2),
                'حالة',status,'قيمة',value) ORDER BY id) AS evidence
      FROM s
    )
    SELECT jsonb_build_object(
        'حكم',CASE WHEN distinct_values>1 THEN 'متعارض'
                    WHEN found>0 THEN 'موجود'
                    WHEN partial THEN 'غير-محسوم' ELSE 'لا-بيانات' END,
        'ناقص',partial,'قيمة',CASE WHEN distinct_values=1 THEN value ELSE NULL END,
        'أدلة',evidence)
    FROM result;
$$;
