-- Isolated benchmark schema: exact sequential generations and append-only observations,
-- not the default PostgreSQL transaction model. Only the O subset is implemented.
CREATE SCHEMA bdb_tx_bench;
SET search_path TO bdb_tx_bench, public;
CREATE TABLE head (singleton boolean PRIMARY KEY CHECK (singleton), generation bigint NOT NULL, event_bound bigint NOT NULL);
INSERT INTO head VALUES (true, 0, 0);
CREATE TABLE commits (generation bigint PRIMARY KEY, request_id text UNIQUE NOT NULL, raw_request text NOT NULL, base bigint NOT NULL, first_event bigint NOT NULL, last_event bigint NOT NULL);
CREATE TABLE events (id bigint PRIMARY KEY, generation bigint NOT NULL REFERENCES commits(generation) DEFERRABLE INITIALLY DEFERRED, topic text NOT NULL, sign text NOT NULL CHECK(sign IN ('+','-')), source text NOT NULL);
CREATE INDEX events_topic_gen ON events(topic, generation, id);
CREATE FUNCTION receipt(c commits) RETURNS jsonb LANGUAGE SQL STABLE AS $$
  SELECT jsonb_build_object('أحداث', jsonb_build_array(c.first_event,c.last_event), 'أساس',c.base,'جيل',c.generation,'حالة','ملتزمة','حد',c.last_event,'معاملة',c.request_id,'هوية','tx-lab')
$$;
CREATE FUNCTION begin_tx() RETURNS jsonb LANGUAGE SQL STABLE AS $$
  SELECT jsonb_build_object('أساس',generation,'حد',event_bound,'هوية','tx-lab') FROM head
$$;
CREATE FUNCTION commit_tx(raw text) RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE req jsonb := raw::jsonb; ops jsonb; reqid text; b bigint; h head; c commits; o jsonb; conflicts jsonb; t text;
BEGIN
  -- Benchmark subset: exactly two observations, with explicit source and sign.
  IF jsonb_typeof(req) <> 'object' OR NOT (req ?& ARRAY['هوية','معاملة','أساس','عمليات']) OR (SELECT count(*) FROM jsonb_object_keys(req)) <> 4 OR req->>'هوية' <> 'tx-lab' THEN RAISE EXCEPTION 'invalid request'; END IF;
  reqid := req->>'معاملة'; b := (req->>'أساس')::bigint; ops := req->'عمليات';
  IF reqid IS NULL OR reqid !~ '^[A-Za-z0-9_-]{1,64}$' OR b IS NULL OR b < 0 OR jsonb_typeof(ops) <> 'array' OR jsonb_array_length(ops) <> 2 THEN RAISE EXCEPTION 'invalid request'; END IF;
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
    (SELECT DISTINCT e.topic FROM events e WHERE e.generation>b AND e.topic IN (ops->0->>1, ops->1->>1)) x;
  IF jsonb_array_length(conflicts)>0 THEN RETURN jsonb_build_object('أساس',b,'حالة','تعارض','مواضيع',conflicts); END IF;
  INSERT INTO commits VALUES(h.generation+1,reqid,raw,b,h.event_bound+1,h.event_bound+2) RETURNING * INTO c;
  INSERT INTO events SELECT h.event_bound+ordinality, c.generation, value->>1, value->>2, value->>3 FROM jsonb_array_elements(ops) WITH ORDINALITY;
  UPDATE head SET generation=c.generation,event_bound=c.last_event WHERE singleton;
  RETURN receipt(c);
END $$;
CREATE FUNCTION read_tx(b bigint, t text) RETURNS jsonb LANGUAGE plpgsql STABLE AS $$
DECLARE bound bigint; pos jsonb; neg jsonb; proof jsonb; state text;
BEGIN
  IF b=0 THEN bound:=0;
  ELSE SELECT last_event INTO bound FROM commits WHERE generation=b; END IF;
  IF bound IS NULL THEN RAISE EXCEPTION 'unknown generation'; END IF;
  SELECT coalesce(jsonb_agg(id ORDER BY id) FILTER(WHERE sign='+'),'[]'::jsonb),
         coalesce(jsonb_agg(id ORDER BY id) FILTER(WHERE sign='-'),'[]'::jsonb),
         coalesce(jsonb_agg(jsonb_build_object('أدلة','[]'::jsonb,'إشارة',sign,'رقم',id,'شروط','[]'::jsonb,'قاعدة',0,'مصدر',source,'مكتمل',true,'موضوع',topic,'ناقص','[]'::jsonb,'نوع','O') ORDER BY id),'[]'::jsonb)
  INTO pos,neg,proof FROM events WHERE generation<=b AND topic=t;
  state:=CASE WHEN jsonb_array_length(pos)>0 AND jsonb_array_length(neg)>0 THEN 'متناقض' WHEN jsonb_array_length(pos)>0 THEN 'صحيح' WHEN jsonb_array_length(neg)>0 THEN 'باطل' ELSE 'مجهول' END;
  RETURN jsonb_build_object('البرهان',proof,'تأييد',pos,'تعارض',CASE WHEN state='متناقض' THEN jsonb_build_array(pos,neg) ELSE '[]'::jsonb END,'ثقة',NULL,'حالة',state,'معلّق','[]'::jsonb,'موضوع',t,'نسخة',bound,'نفي',neg);
END $$;
