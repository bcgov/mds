-- Decommission oracle_fdw.

-- Abort unless the schemas contain nothing but foreign tables.
DO
$$
DECLARE
    sch TEXT;
BEGIN
    FOREACH sch IN ARRAY ARRAY['mms', 'mms_now_nros', 'mms_now_vfcbc']
    LOOP
        IF EXISTS (
            SELECT FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = sch AND c.relkind <> 'f'
            UNION ALL
            SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = sch
            UNION ALL
            SELECT FROM pg_type ty JOIN pg_namespace n ON n.oid = ty.typnamespace
                WHERE n.nspname = sch AND ty.typtype <> 'c' AND ty.typelem = 0
        ) THEN
            RAISE EXCEPTION 'Schema % contains objects other than foreign tables; refusing to drop it', sch;
        END IF;
    END LOOP;
END
$$;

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
