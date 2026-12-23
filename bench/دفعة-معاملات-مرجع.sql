-- Optional same-publication group for the synthetic O subset only.
-- Install after bench/معاملات-مرجع.sql, in the isolated bdb_tx_bench schema.
SET search_path TO bdb_tx_bench,public;
CREATE FUNCTION commit_group(raws text[]) RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE raw text; r jsonb; results jsonb := '[]'::jsonb; rejected jsonb; initial_generation bigint;
BEGIN
  IF cardinality(raws) NOT BETWEEN 1 AND 16 THEN RAISE EXCEPTION 'invalid group size'; END IF;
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
