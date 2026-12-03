-- Sakshyam backend tables, change 002 (Harish Ram S). For project qwoopzpfkeqwuqnqizjs.
-- Touches only the backend's own tables. Safe to run twice.

BEGIN;

-- 1. Headlines carry people's names: the backend clears `title` together with `raw_text` after export.
ALTER TABLE articles ALTER COLUMN title DROP NOT NULL;

-- 2. OPTIONAL: make "append-only" a database rule, not just a convention.
--    Any UPDATE or DELETE on reviews or change_log is rejected, whoever sends it (service role included).
CREATE OR REPLACE FUNCTION forbid_update_delete() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION '% is append-only: % is not allowed', TG_TABLE_NAME, TG_OP;
END;
$$;

DROP TRIGGER IF EXISTS reviews_append_only ON reviews;
CREATE TRIGGER reviews_append_only BEFORE UPDATE OR DELETE ON reviews
  FOR EACH ROW EXECUTE FUNCTION forbid_update_delete();

DROP TRIGGER IF EXISTS change_log_append_only ON change_log;
CREATE TRIGGER change_log_append_only BEFORE UPDATE OR DELETE ON change_log
  FOR EACH ROW EXECUTE FUNCTION forbid_update_delete();

COMMIT;
