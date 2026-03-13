-- ============================================================================
-- insert_test_subscribers.sql  (FAST bulk-insert version)
-- Inserts N subscribers using set-based INSERT..SELECT instead of row-by-row.
--
-- Usage:
--   psql -U tas -d ims -h 192.168.179.75 -v num_subs=10000 -f insert_test_subscribers.sql
-- ============================================================================

\if :{?num_subs}
\else
  \set num_subs 10
\endif

SET search_path TO ims, public;

-- Pass psql variable into a temp table for the DO block
DROP TABLE IF EXISTS _insert_config;
CREATE TEMP TABLE _insert_config (num_subs INT);
INSERT INTO _insert_config VALUES (:num_subs);

-- ============================================================================
-- 1. Seed reference tables (idempotent)
-- ============================================================================
INSERT INTO "PLMN" (plmn)
VALUES ('40401'), ('40402'), ('40403'), ('40405'), ('40410')
ON CONFLICT (plmn) DO NOTHING;

INSERT INTO "POD_DETAILS" (pod_name)
VALUES ('tas-0'), ('tas-1'), ('tas-2'), ('tas-3')
ON CONFLICT (pod_name) DO NOTHING;

-- ============================================================================
-- 2. Bulk insert N subscribers  (7 fast INSERT..SELECT statements)
-- ============================================================================
DO $$
DECLARE
    total_subs INT;
    v_base     BIGINT;
BEGIN
    SELECT num_subs INTO total_subs FROM _insert_config;

    -- Auto-detect next MSISDN to avoid duplicates
    SELECT COALESCE(MAX(msisdn::BIGINT), 919876500000) + 1
      INTO v_base
      FROM "SUBS_INFO"
     WHERE msisdn ~ '^[0-9]+$';

    RAISE NOTICE 'Bulk-inserting % subscribers starting from MSISDN %', total_subs, v_base;

    -- =====================================================================
    -- SUBS_INFO  (one row per subscriber)
    -- =====================================================================
    INSERT INTO "SUBS_INFO" (msisdn, country_code, area_code, subs_type, cname, opr_id, plmn)
    SELECT
        (v_base + i - 1)::TEXT,                                 -- msisdn
        '91',                                                    -- country_code
        '',                                                      -- area_code
        CASE i % 3 WHEN 0 THEN '32' WHEN 1 THEN '12' ELSE '32' END,  -- subs_type
        'Test Subscriber ' || i,                                 -- cname
        '',                                                      -- opr_id
        (ARRAY['40401','40402','40403','40405','40410'])[1 + (i % 5)]  -- plmn
    FROM generate_series(1, total_subs) AS i;

    RAISE NOTICE '  ✓ SUBS_INFO done (% rows)', total_subs;

    -- =====================================================================
    -- SUBS_REGISTRATION
    -- =====================================================================
    INSERT INTO "SUBS_REGISTRATION" (subs_id, pod_name, reg_state, last_reg_time)
    SELECT
        s.id,
        (ARRAY['tas-0','tas-1','tas-2','tas-3'])[1 + (ROW_NUMBER() OVER (ORDER BY s.id) % 4)],
        'REGISTERED',
        NOW() - (random() * INTERVAL '30 days')
    FROM "SUBS_INFO" s
    WHERE s.msisdn::BIGINT >= v_base
      AND s.msisdn::BIGINT < v_base + total_subs
      AND NOT EXISTS (SELECT 1 FROM "SUBS_REGISTRATION" r WHERE r.subs_id = s.id);

    RAISE NOTICE '  ✓ SUBS_REGISTRATION done';

    -- =====================================================================
    -- MMTEL_SERVICES
    -- =====================================================================
    INSERT INTO "MMTEL_SERVICES" (
        subs_id, oip, oir, tip, tir,
        cfu_tgt, cfb_tgt, cfna_tgt, cfnr_tgt,
        cfu_rule_deactivated, cfb_rule_deactivated,
        cfna_rule_deactivated, cfnr_rule_deactivated,
        cw_active, conf_authorized
    )
    SELECT
        s.id,
        -- Profile 0(mod0): oip=false  Profile 1(mod1): oip=false  Profile 2(mod2): oip=true
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 = 2 THEN 'true' ELSE 'false' END,
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 != 2 THEN 'true' ELSE '' END,  -- oir
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 != 2 THEN 'true' ELSE '' END,  -- tip
        '',  -- tir always empty
        '', '', '', '',  -- cfu/cfb/cfna/cfnr targets always empty
        -- profile 1 has cf rules deactivated='present'
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 = 1 THEN 'present' ELSE '' END,
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 = 1 THEN 'present' ELSE '' END,
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 = 1 THEN 'present' ELSE '' END,
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 = 1 THEN 'present' ELSE '' END,
        -- cw_active: profile 0 = '', profile 1 & 2 = 'true'
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 = 0 THEN '' ELSE 'true' END,
        -- conf_authorized: profile 0 & 2 = 'true', profile 1 = ''
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 = 1 THEN '' ELSE 'true' END
    FROM "SUBS_INFO" s
    WHERE s.msisdn::BIGINT >= v_base
      AND s.msisdn::BIGINT < v_base + total_subs
      AND NOT EXISTS (SELECT 1 FROM "MMTEL_SERVICES" m WHERE m.subs_id = s.id);

    RAISE NOTICE '  ✓ MMTEL_SERVICES done';

    -- =====================================================================
    -- ODB_SERVICES
    -- =====================================================================
    INSERT INTO "ODB_SERVICES" (subs_id, outgoing_barring, incoming_barring)
    SELECT
        s.id,
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 != 2 THEN 'present' ELSE '' END,
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 != 2 THEN '1'       ELSE '' END
    FROM "SUBS_INFO" s
    WHERE s.msisdn::BIGINT >= v_base
      AND s.msisdn::BIGINT < v_base + total_subs
      AND NOT EXISTS (SELECT 1 FROM "ODB_SERVICES" o WHERE o.subs_id = s.id);

    RAISE NOTICE '  ✓ ODB_SERVICES done';

    -- =====================================================================
    -- SIP_SERVICES
    -- =====================================================================
    INSERT INTO "SIP_SERVICES" (
        subs_id, icb_active, bl_allow, bl_rule_deactivated, bl_identity,
        wl_allow, wl_rule_deactivated, wl_identity,
        dnd_rule_deactivated, acr_rule_deactivated,
        prbt_active, prbt_tgt, cfnrd_tgt, vt, cnapt_active
    )
    SELECT
        s.id,
        -- Profiles 0 & 1: rich SIP; Profile 2: empty
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 != 2 THEN 'true' ELSE '' END,   -- icb
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 != 2 THEN 'false' ELSE '' END,  -- bl_allow
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 != 2 THEN 'present' ELSE '' END,-- bl_rule
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 = 1  THEN 'present' ELSE '' END,-- bl_identity (profile 1 only)
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 != 2 THEN 'true' ELSE '' END,   -- wl_allow
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 != 2 THEN 'present' ELSE '' END,-- wl_rule
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 = 1  THEN 'present' ELSE '' END,-- wl_identity (profile 1 only)
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 != 2 THEN 'present' ELSE '' END,-- dnd_rule
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 != 2 THEN 'present' ELSE '' END,-- acr_rule
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 != 2 THEN 'true' ELSE '' END,   -- prbt
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 != 2 THEN 'present' ELSE '' END,-- prbt_tgt
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 != 2 THEN 'present' ELSE '' END,-- cfnrd_tgt
        CASE WHEN (ROW_NUMBER() OVER (ORDER BY s.id)) % 3 != 2 THEN '1' ELSE '' END,      -- vt
        ''  -- cnapt_active always empty
    FROM "SUBS_INFO" s
    WHERE s.msisdn::BIGINT >= v_base
      AND s.msisdn::BIGINT < v_base + total_subs
      AND NOT EXISTS (SELECT 1 FROM "SIP_SERVICES" sp WHERE sp.subs_id = s.id);

    RAISE NOTICE '  ✓ SIP_SERVICES done';

    -- =====================================================================
    -- CAMEL_SERVICES
    -- =====================================================================
    INSERT INTO "CAMEL_SERVICES" (subs_id, camel_phases, gsm_scf_address, service_key)
    SELECT s.id, '', '', ''
    FROM "SUBS_INFO" s
    WHERE s.msisdn::BIGINT >= v_base
      AND s.msisdn::BIGINT < v_base + total_subs
      AND NOT EXISTS (SELECT 1 FROM "CAMEL_SERVICES" c WHERE c.subs_id = s.id);

    RAISE NOTICE '  ✓ CAMEL_SERVICES done';

    -- =====================================================================
    -- VAS_SERVICES
    -- =====================================================================
    INSERT INTO "VAS_SERVICES" (subs_id, vas_active, mca_number, mca_rule_deactivated, mca_time)
    SELECT s.id, '', '', '', NULL
    FROM "SUBS_INFO" s
    WHERE s.msisdn::BIGINT >= v_base
      AND s.msisdn::BIGINT < v_base + total_subs
      AND NOT EXISTS (SELECT 1 FROM "VAS_SERVICES" v WHERE v.subs_id = s.id);

    RAISE NOTICE '  ✓ VAS_SERVICES done';
    RAISE NOTICE '🚀 Successfully bulk-inserted % subscribers!', total_subs;
END $$;

-- ============================================================================
-- 3. Verification
-- ============================================================================
\echo ''
\echo '===== Row counts ====='
SELECT 'SUBS_INFO' AS "Table", COUNT(*) AS "Rows" FROM "SUBS_INFO"
UNION ALL SELECT 'SUBS_REGISTRATION', COUNT(*) FROM "SUBS_REGISTRATION"
UNION ALL SELECT 'MMTEL_SERVICES',    COUNT(*) FROM "MMTEL_SERVICES"
UNION ALL SELECT 'ODB_SERVICES',      COUNT(*) FROM "ODB_SERVICES"
UNION ALL SELECT 'SIP_SERVICES',      COUNT(*) FROM "SIP_SERVICES"
UNION ALL SELECT 'CAMEL_SERVICES',    COUNT(*) FROM "CAMEL_SERVICES"
UNION ALL SELECT 'VAS_SERVICES',      COUNT(*) FROM "VAS_SERVICES"
ORDER BY "Table";

\echo ''
\echo '===== Subscribers per type ====='
SELECT subs_type, COUNT(*) FROM "SUBS_INFO" GROUP BY subs_type ORDER BY subs_type;

\echo ''
\echo '===== Subscribers per pod ====='
SELECT pod_name, COUNT(*) FROM "SUBS_REGISTRATION" GROUP BY pod_name ORDER BY pod_name;
