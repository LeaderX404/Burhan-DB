CREATE TABLE fact (
    seq integer PRIMARY KEY, k text NOT NULL, v text NOT NULL,
    active integer NOT NULL, source text NOT NULL
);
CREATE TABLE rule_version (
    seq integer PRIMARY KEY, k text NOT NULL, field1 text NOT NULL,
    wanted1 text NOT NULL, field2 text NOT NULL, wanted2 text NOT NULL,
    source text NOT NULL
);
CREATE TABLE request (id integer PRIMARY KEY, k text NOT NULL, v0 integer NOT NULL, v1 integer NOT NULL);
CREATE INDEX fact_history ON fact (k, seq DESC) INCLUDE (v, active, source);
CREATE INDEX rule_history ON rule_version (k, seq DESC) INCLUDE (field1, wanted1, field2, wanted2, source);
