-- Creates the read-only user that Redash should use for the YouTube data source.
-- Run it as the owner of the tables, after loading the data:
--   psql -h localhost -U postgres -d postgres -v password=choose-a-password -f database/readonly_user.sql
CREATE ROLE redash_reader LOGIN PASSWORD :'password';
ALTER ROLE redash_reader SET default_transaction_read_only = on;
ALTER ROLE redash_reader SET statement_timeout = '30s';

GRANT USAGE ON SCHEMA public TO redash_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO redash_reader;
-- Loading the data again replaces the tables, so cover future ones too.
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO redash_reader;
