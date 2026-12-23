-- Same O-only ledger subset with variable-sized prefill operations and exact receipts.
-- Apply after the original transaction and group reference scripts in an isolated schema.
SET search_path TO bdb_tx_bench,public;
CREATE OR REPLACE FUNCTION receipt(c commits) RETURNS jsonb LANGUAGE SQL STABLE AS $$
  SELECT jsonb_build_object('أحداث', (SELECT jsonb_agg(n ORDER BY n) FROM generate_series(c.first_event,c.last_event) n), 'أساس',c.base,'جيل',c.generation,'حالة','ملتزمة','حد',c.last_event,'معاملة',c.request_id,'هوية','tx-lab')
$$;
CREATE OR REPLACE FUNCTION commit_tx(raw text) RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE req jsonb := raw::jsonb; ops jsonb; reqid text; b bigint; h head; c commits; o jsonb; conflicts jsonb; t text;
BEGIN
  -- Benchmark subset: one to 64 observations, with explicit source and sign.
  IF jsonb_typeof(req) <> 'object' OR NOT (req ?& ARRAY['هوية','معاملة','أساس','عمليات']) OR (SELECT count(*) FROM jsonb_object_keys(req)) <> 4 OR req->>'هوية' <> 'tx-lab' THEN RAISE EXCEPTION 'invalid request'; END IF;
  reqid := req->>'معاملة'; b := (req->>'أساس')::bigint; ops := req->'عمليات';
  IF reqid IS NULL OR reqid !~ '^[A-Za-z0-9_-]{1,64}$' OR b IS NULL OR b < 0 OR jsonb_typeof(ops) <> 'array' OR jsonb_array_length(ops) NOT BETWEEN 1 AND 64 THEN RAISE EXCEPTION 'invalid request'; END IF;
  FOR o IN SELECT value FROM jsonb_array_elements(ops) LOOP
    IF jsonb_typeof(o) <> 'array' OR jsonb_array_length(o) <> 4 OR o->>0 <> 'O' OR jsonb_typeof(o->1) <> 'string' OR length(o->>1) NOT BETWEEN 1 AND 64 OR o->>2 NOT IN ('+','-') OR jsonb_typeof(o->3) <> 'string' OR length(o->>3) NOT BETWEEN 1 AND 128 THEN RAISE EXCEPTION 'invalid observation'; END IF;
  END LOOP;
  -- The serialized head preserves the same exact generation and consecutive event
  -- assignment as Burhan's ledger; PostgreSQL normally does not need a global lock.
  SELECT * INTO h FROM head WHERE singleton FOR UPDATE;
  IF b > h.generation THEN RAISE EXCEPTION 'future base'; END IF;
  SELECT * INTO c FROM commits WHERE request_id=reqid;
  IF FOUND THEN
    IF c.raw_request <> raw THEN RAISE EXCEPTION 'transaction ID reused with other request'; END IF;
    RETURN receipt(c);
  END IF;
  SELECT coalesce(jsonb_agg(topic ORDER BY topic),'[]'::jsonb) INTO conflicts FROM
    (SELECT DISTINCT e.topic FROM events e WHERE e.generation>b AND e.topic IN (SELECT value->>1 FROM jsonb_array_elements(ops))) x;
  IF jsonb_array_length(conflicts)>0 THEN RETURN jsonb_build_object('أساس',b,'حالة','تعارض','مواضيع',conflicts); END IF;
  INSERT INTO commits VALUES(h.generation+1,reqid,raw,b,h.event_bound+1,h.event_bound+jsonb_array_length(ops)) RETURNING * INTO c;
  INSERT INTO events SELECT h.event_bound+ordinality, c.generation, value->>1, value->>2, value->>3 FROM jsonb_array_elements(ops) WITH ORDINALITY;
  UPDATE head SET generation=c.generation,event_bound=c.last_event WHERE singleton;
  RETURN receipt(c);
END $$;
CREATE OR REPLACE FUNCTION commit_group(raws text[]) RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE raw text; r jsonb; results jsonb := '[]'::jsonb; rejected jsonb; initial_generation bigint;
BEGIN
  IF cardinality(raws) NOT BETWEEN 1 AND 16 OR (SELECT sum(jsonb_array_length(x::jsonb->'عمليات')) FROM unnest(raws) x) > 256 THEN RAISE EXCEPTION 'invalid group size'; END IF;
  SELECT generation INTO initial_generation FROM head WHERE singleton FOR UPDATE;
  FOREACH raw IN ARRAY raws LOOP
    IF (raw::jsonb->>'أساس')::bigint > initial_generation THEN RAISE EXCEPTION 'future group base'; END IF;
  END LOOP;
  BEGIN
    FOREACH raw IN ARRAY raws LOOP
      r:=commit_tx(raw);
      IF r->>'حالة'='تعارض' THEN
        rejected:=r || jsonb_build_object('معاملة',raw::jsonb->>'معاملة');
        RAISE EXCEPTION 'group conflict' USING ERRCODE='BZ001';
      END IF;
      results:=results || jsonb_build_array(r);
    END LOOP;
  EXCEPTION WHEN SQLSTATE 'BZ001' THEN
    -- The block is a subtransaction; all newly created receipts/events roll back.
    RETURN rejected;
  END;
  RETURN jsonb_build_object('حالة','ملتزمة','إيصالات',results);
END $$;
