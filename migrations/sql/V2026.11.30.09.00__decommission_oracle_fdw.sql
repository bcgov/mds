-- Decommission oracle_fdw.

DROP SCHEMA IF EXISTS mms CASCADE;
DROP SERVER IF EXISTS oracle_fdw CASCADE;
DROP EXTENSION IF EXISTS oracle_fdw;

DO
$$
BEGIN
    IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'fdw_reader') THEN
        DROP OWNED BY fdw_reader;
        DROP ROLE fdw_reader;
    END IF;
END
$$;
