COPY (
SELECT q.id, w.world,
    CASE WHEN f1.active = 1 AND f1.v = r.wanted1 AND f2.active = 1 AND f2.v = r.wanted2
        THEN 1 ELSE 0 END,
    r.seq, coalesce(f1.seq, 0), coalesce(f2.seq, 0),
    r.source, coalesce(f1.source, ''), coalesce(f2.source, '')
FROM request q
CROSS JOIN LATERAL (
    VALUES (0,q.v0,q.v0),(1,q.v1,q.v0),(2,q.v0,q.v1),(3,q.v1,q.v1)
) AS w(world,vfact,vrule)
JOIN LATERAL (
    SELECT * FROM rule_version r WHERE r.k=q.k AND r.seq <= w.vrule ORDER BY r.seq DESC LIMIT 1
) r ON true
LEFT JOIN LATERAL (
    SELECT * FROM fact f WHERE f.k=r.field1 AND f.seq <= w.vfact ORDER BY f.seq DESC LIMIT 1
) f1 ON true
LEFT JOIN LATERAL (
    SELECT * FROM fact f WHERE f.k=r.field2 AND f.seq <= w.vfact ORDER BY f.seq DESC LIMIT 1
) f2 ON true
ORDER BY q.id, w.world
) TO STDOUT WITH (FORMAT text, DELIMITER '|');
