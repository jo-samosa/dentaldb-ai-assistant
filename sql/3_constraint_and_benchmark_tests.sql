-- ============================================================================
-- DentalDB Showcase Verification Suite: Constraints, Benchmarks & Indexing
-- Author: Jo Samosa
-- Alignment: Reproduces the Week 8 non-destructive constraint proofs (C1-C5),
--            domain benchmark queries (B1a-B4), and EXPLAIN ANALYZE indexing
--            checks (P1-P3) documented in Appendix B of the Week 10 Report.
-- Safe to re-run repeatedly (idempotent; preserves all 270 rows).
-- ============================================================================

USE DentalDB;

-- ============================================================================
-- SECTION 1: NON-DESTRUCTIVE CONSTRAINT PROOF PROCEDURE (C1 - C5)
-- ============================================================================

DROP PROCEDURE IF EXISTS sp_run_constraint_tests;

DELIMITER $$
CREATE PROCEDURE sp_run_constraint_tests()
BEGIN
    DECLARE v_result VARCHAR(255);
    DECLARE v_rows_before INT DEFAULT 0;
    DECLARE v_rows_after INT DEFAULT 0;

    DROP TEMPORARY TABLE IF EXISTS tmp_constraint_results;
    CREATE TEMPORARY TABLE tmp_constraint_results (
        Test_ID VARCHAR(10),
        Constraint_Tested VARCHAR(120),
        Expected_Error VARCHAR(40),
        Status VARCHAR(20),
        Detail VARCHAR(255)
    );

    SELECT
        (SELECT COUNT(*) FROM Plan) +
        (SELECT COUNT(*) FROM Procedure_Code) +
        (SELECT COUNT(*) FROM Plan_Procedure) +
        (SELECT COUNT(*) FROM Member) +
        (SELECT COUNT(*) FROM Claim)
    INTO v_rows_before;

    -- C1: Invalid Claim_Status ('Aproved') -> Expected MySQL Error 3819 (CHECK)
    BEGIN
        DECLARE EXIT HANDLER FOR 3819
        BEGIN
            INSERT INTO tmp_constraint_results
            VALUES ('C1', 'chk_claim_status (invalid typo Aproved)', 'Error 3819', 'PASS',
                    'Blocked by CHECK constraint chk_claim_status');
        END;

        INSERT INTO Claim (Claim_ID, Member_ID, CDT_Code, Date_Of_Service, Claim_Status,
                           Billed_Amount, Plan_Paid_Amount, Denial_Reason_Code)
        VALUES (9901, 101, 'D0120', '2026-12-01', 'Aproved', 65.00, 65.00, NULL);

        DELETE FROM Claim WHERE Claim_ID = 9901;
        INSERT INTO tmp_constraint_results
        VALUES ('C1', 'chk_claim_status (invalid typo Aproved)', 'Error 3819', 'FAIL',
                'Invalid status unexpectedly inserted');
    END;

    -- C2: Negative Billed_Amount (-$75.00) -> Expected MySQL Error 3819 (CHECK)
    BEGIN
        DECLARE EXIT HANDLER FOR 3819
        BEGIN
            INSERT INTO tmp_constraint_results
            VALUES ('C2', 'chk_claim_billed (negative Billed_Amount)', 'Error 3819', 'PASS',
                    'Blocked by CHECK constraint chk_claim_billed');
        END;

        INSERT INTO Claim (Claim_ID, Member_ID, CDT_Code, Date_Of_Service, Claim_Status,
                           Billed_Amount, Plan_Paid_Amount, Denial_Reason_Code)
        VALUES (9902, 101, 'D0120', '2026-12-01', 'Pending', -75.00, 0.00, NULL);

        DELETE FROM Claim WHERE Claim_ID = 9902;
        INSERT INTO tmp_constraint_results
        VALUES ('C2', 'chk_claim_billed (negative Billed_Amount)', 'Error 3819', 'FAIL',
                'Negative billed amount unexpectedly inserted');
    END;

    -- C3: Denied claim with Paid > 0 and NULL Denial_Reason_Code -> Error 3819
    BEGIN
        DECLARE EXIT HANDLER FOR 3819
        BEGIN
            INSERT INTO tmp_constraint_results
            VALUES ('C3', 'chk_claim_status_logic (Denied paid > 0 / NULL reason)', 'Error 3819', 'PASS',
                    'Blocked by CHECK constraint chk_claim_status_logic');
        END;

        INSERT INTO Claim (Claim_ID, Member_ID, CDT_Code, Date_Of_Service, Claim_Status,
                           Billed_Amount, Plan_Paid_Amount, Denial_Reason_Code)
        VALUES (9903, 101, 'D0120', '2026-12-01', 'Denied', 100.00, 50.00, NULL);

        DELETE FROM Claim WHERE Claim_ID = 9903;
        INSERT INTO tmp_constraint_results
        VALUES ('C3', 'chk_claim_status_logic (Denied paid > 0 / NULL reason)', 'Error 3819', 'FAIL',
                'Inconsistent denied claim unexpectedly inserted');
    END;

    -- C4: Orphan Claim referencing nonexistent Member_ID = 999 -> Error 1452 (FK)
    BEGIN
        DECLARE EXIT HANDLER FOR 1452
        BEGIN
            INSERT INTO tmp_constraint_results
            VALUES ('C4', 'fk_claim_member (orphan Member_ID = 999)', 'Error 1452', 'PASS',
                    'Blocked by FOREIGN KEY constraint fk_claim_member');
        END;

        INSERT INTO Claim (Claim_ID, Member_ID, CDT_Code, Date_Of_Service, Claim_Status,
                           Billed_Amount, Plan_Paid_Amount, Denial_Reason_Code)
        VALUES (9904, 999, 'D0120', '2026-12-01', 'Pending', 65.00, 0.00, NULL);

        DELETE FROM Claim WHERE Claim_ID = 9904;
        INSERT INTO tmp_constraint_results
        VALUES ('C4', 'fk_claim_member (orphan Member_ID = 999)', 'Error 1452', 'FAIL',
                'Orphan claim unexpectedly inserted');
    END;

    -- C5: Attempt DELETE on active Plan_ID = 1 -> Error 1451 (ON DELETE RESTRICT)
    BEGIN
        DECLARE EXIT HANDLER FOR 1451
        BEGIN
            INSERT INTO tmp_constraint_results
            VALUES ('C5', 'ON DELETE RESTRICT on active Plan_ID = 1', 'Error 1451', 'PASS',
                    'Blocked by ON DELETE RESTRICT preserving historical records');
        END;

        DELETE FROM Plan WHERE Plan_ID = 1;
        INSERT INTO tmp_constraint_results
        VALUES ('C5', 'ON DELETE RESTRICT on active Plan_ID = 1', 'Error 1451', 'FAIL',
                'Active plan unexpectedly deleted');
    END;

    SELECT
        (SELECT COUNT(*) FROM Plan) +
        (SELECT COUNT(*) FROM Procedure_Code) +
        (SELECT COUNT(*) FROM Plan_Procedure) +
        (SELECT COUNT(*) FROM Member) +
        (SELECT COUNT(*) FROM Claim)
    INTO v_rows_after;

    SELECT * FROM tmp_constraint_results;
    SELECT v_rows_before AS Rows_Before, v_rows_after AS FINAL_VERIFY_TOTAL_ROWS;
    DROP TEMPORARY TABLE IF EXISTS tmp_constraint_results;
END$$
DELIMITER ;

CALL sp_run_constraint_tests();

-- ============================================================================
-- SECTION 2: DOMAIN BENCHMARK QUERIES (B1a - B4)
-- ============================================================================

-- B1a: Remaining Preventive Frequency for Alex Morgan (Member 101, Plan 1)
SELECT
    m.Member_ID,
    CONCAT(m.First_Name, ' ', m.Last_Name) AS Member_Name,
    p.Plan_Name,
    pc.CDT_Code,
    pc.Procedure_Description,
    pp.Standard_Coinsurance AS Insurer_Coinsurance_Pct,
    pp.Annual_Frequency_Limit,
    COUNT(c.Claim_ID) AS Approved_Used_2026,
    GREATEST(pp.Annual_Frequency_Limit - COUNT(c.Claim_ID), 0) AS Remaining_Visits_2026
FROM Member m
JOIN Plan p ON m.Plan_ID = p.Plan_ID
JOIN Plan_Procedure pp ON p.Plan_ID = pp.Plan_ID
JOIN Procedure_Code pc ON pp.CDT_Code = pc.CDT_Code
LEFT JOIN Claim c
    ON c.Member_ID = m.Member_ID
   AND c.CDT_Code = pc.CDT_Code
   AND c.Claim_Status = 'Approved'
   AND c.Date_Of_Service BETWEEN '2026-01-01' AND '2026-12-31'
WHERE m.Member_ID = 101
  AND pc.Service_Category = 'Preventive'
GROUP BY m.Member_ID, m.First_Name, m.Last_Name, p.Plan_Name,
         pc.CDT_Code, pc.Procedure_Description,
         pp.Standard_Coinsurance, pp.Annual_Frequency_Limit
ORDER BY pc.CDT_Code;

-- B1b: Remaining Annual Maximum + D2750 Crown Rule for Alex Morgan (Member 101)
SELECT
    m.Member_ID,
    CONCAT(m.First_Name, ' ', m.Last_Name) AS Member_Name,
    p.Plan_Name,
    p.Annual_Maximum,
    COALESCE(SUM(CASE WHEN c.Claim_Status = 'Approved' THEN c.Plan_Paid_Amount ELSE 0.00 END), 0.00) AS Plan_Paid_YTD,
    p.Annual_Maximum - COALESCE(SUM(CASE WHEN c.Claim_Status = 'Approved' THEN c.Plan_Paid_Amount ELSE 0.00 END), 0.00) AS Remaining_Annual_Max,
    p.Deductible_Amount,
    pp.CDT_Code AS Target_Procedure,
    pp.Standard_Coinsurance AS D2750_Insurer_Coinsurance_Pct,
    pp.Deductible_Applies AS D2750_Deductible_Applies
FROM Member m
JOIN Plan p ON m.Plan_ID = p.Plan_ID
JOIN Plan_Procedure pp ON p.Plan_ID = pp.Plan_ID AND pp.CDT_Code = 'D2750'
LEFT JOIN Claim c
    ON c.Member_ID = m.Member_ID
   AND c.Date_Of_Service BETWEEN '2026-01-01' AND '2026-12-31'
WHERE m.Member_ID = 101
GROUP BY m.Member_ID, m.First_Name, m.Last_Name, p.Plan_Name,
         p.Annual_Maximum, p.Deductible_Amount,
         pp.CDT_Code, pp.Standard_Coinsurance, pp.Deductible_Applies;

-- B2a: Denied Claims Detail for Casey Davis (Member 104)
SELECT
    c.Claim_ID,
    m.Member_ID,
    CONCAT(m.First_Name, ' ', m.Last_Name) AS Member_Name,
    c.CDT_Code,
    pc.Procedure_Description,
    c.Date_Of_Service,
    c.Claim_Status,
    c.Billed_Amount,
    c.Plan_Paid_Amount,
    c.Denial_Reason_Code
FROM Claim c
JOIN Member m ON c.Member_ID = m.Member_ID
JOIN Procedure_Code pc ON c.CDT_Code = pc.CDT_Code
WHERE c.Member_ID = 104
  AND c.Claim_Status = 'Denied'
ORDER BY c.Date_Of_Service, c.Claim_ID;

-- B2b: Denial Reason Distribution Across All 6 Standardized Denial Codes
SELECT
    Denial_Reason_Code,
    COUNT(*) AS Denied_Claim_Count,
    SUM(Billed_Amount) AS Total_Denied_Billed
FROM Claim
WHERE Claim_Status = 'Denied'
GROUP BY Denial_Reason_Code
ORDER BY Denied_Claim_Count DESC, Denial_Reason_Code ASC;

-- B3: Prosthodontic Coverage Comparison Across Plans 1, 3, and 6
SELECT
    p.Plan_ID,
    p.Plan_Name,
    pc.CDT_Code,
    pc.Procedure_Description,
    pp.Standard_Coinsurance,
    pp.Annual_Frequency_Limit,
    pp.Deductible_Applies,
    CASE WHEN pp.Standard_Coinsurance = 0.00 THEN 'EXCLUDED' ELSE 'COVERED' END AS Coverage_Flag
FROM Plan p
JOIN Plan_Procedure pp ON p.Plan_ID = pp.Plan_ID
JOIN Procedure_Code pc ON pp.CDT_Code = pc.CDT_Code
WHERE p.Plan_ID IN (1, 3, 6)
  AND pc.Service_Category = 'Prosthodontics'
ORDER BY p.Plan_ID, pc.CDT_Code;

-- B4: Late-Year Remaining Maximum + Open Pending-Claim Timing Alert
-- Highlights Taylor Smith (Member 103) pending $1,250 crown & Logan Wright (Member 121) $0 remaining cap
SELECT
    m.Member_ID,
    CONCAT(m.First_Name, ' ', m.Last_Name) AS Member_Name,
    p.Plan_ID,
    p.Plan_Name,
    p.Annual_Maximum,
    COALESCE(SUM(CASE WHEN c.Claim_Status = 'Approved' THEN c.Plan_Paid_Amount ELSE 0.00 END), 0.00) AS Approved_Paid_YTD,
    p.Annual_Maximum - COALESCE(SUM(CASE WHEN c.Claim_Status = 'Approved' THEN c.Plan_Paid_Amount ELSE 0.00 END), 0.00) AS Remaining_Max_Before_Pending,
    SUM(CASE WHEN c.Claim_Status = 'Pending' THEN 1 ELSE 0 END) AS Pending_Claims_Count,
    COALESCE(SUM(CASE WHEN c.Claim_Status = 'Pending' THEN c.Billed_Amount ELSE 0.00 END), 0.00) AS Pending_Billed_Total
FROM Member m
JOIN Plan p ON m.Plan_ID = p.Plan_ID
LEFT JOIN Claim c
    ON c.Member_ID = m.Member_ID
   AND c.Date_Of_Service BETWEEN '2026-01-01' AND '2026-12-31'
WHERE m.Member_ID IN (101, 103, 104, 121)
GROUP BY m.Member_ID, m.First_Name, m.Last_Name, p.Plan_ID, p.Plan_Name, p.Annual_Maximum
ORDER BY m.Member_ID;

-- ============================================================================
-- SECTION 3: PERFORMANCE INDEXES & EXPLAIN ANALYZE VERIFICATION (P1 - P3)
-- Note: idx_claim_member_fk on Claim(Member_ID) stays intact so InnoDB never
-- raises Error 1553 when cycling secondary indexes.
-- ============================================================================

DROP PROCEDURE IF EXISTS sp_rebuild_performance_indexes;

DELIMITER $$
CREATE PROCEDURE sp_rebuild_performance_indexes()
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.statistics
        WHERE table_schema = DATABASE() AND table_name = 'Claim' AND index_name = 'idx_claim_status_date'
    ) THEN
        DROP INDEX idx_claim_status_date ON Claim;
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.statistics
        WHERE table_schema = DATABASE() AND table_name = 'Procedure_Code' AND index_name = 'idx_procedure_service_category'
    ) THEN
        DROP INDEX idx_procedure_service_category ON Procedure_Code;
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.statistics
        WHERE table_schema = DATABASE() AND table_name = 'Claim' AND index_name = 'idx_claim_member_status_date'
    ) THEN
        DROP INDEX idx_claim_member_status_date ON Claim;
    END IF;

    -- P1: Composite status + date index for H2 denied claim audits
    CREATE INDEX idx_claim_status_date
        ON Claim (Claim_Status, Date_Of_Service);

    -- P2: Category index on Procedure_Code for multi-category plan lookups
    CREATE INDEX idx_procedure_service_category
        ON Procedure_Code (Service_Category);

    -- P3: Covering index for single-member approved YTD totals & frequency checks (zero table lookups)
    CREATE INDEX idx_claim_member_status_date
        ON Claim (Member_ID, Claim_Status, Date_Of_Service, CDT_Code, Plan_Paid_Amount);
END$$
DELIMITER ;

CALL sp_rebuild_performance_indexes();
ANALYZE TABLE Plan, Procedure_Code, Plan_Procedure, Member, Claim;

-- P1 EXPLAIN: H2 2026 Denied Claim Audit (expected range scan on idx_claim_status_date)
EXPLAIN
SELECT Claim_ID, Member_ID, CDT_Code, Date_Of_Service, Billed_Amount, Denial_Reason_Code
FROM Claim
WHERE Claim_Status = 'Denied'
  AND Date_Of_Service >= '2026-07-01';

-- P2 EXPLAIN: Plan 1 Prosthodontic Coverage Lookup (expected ref lookup on idx_procedure_service_category)
EXPLAIN
SELECT pc.CDT_Code, pc.Procedure_Description, pp.Standard_Coinsurance
FROM Procedure_Code pc
JOIN Plan_Procedure pp ON pc.CDT_Code = pp.CDT_Code
WHERE pc.Service_Category = 'Prosthodontics'
  AND pp.Plan_ID = 1;

-- P3 EXPLAIN: Member 104 Approved 2026 YTD Total (expected covering range scan 'Using index')
EXPLAIN
SELECT COUNT(*) AS Approved_Claims, SUM(Plan_Paid_Amount) AS Approved_Paid_YTD
FROM Claim
WHERE Member_ID = 104
  AND Claim_Status = 'Approved'
  AND Date_Of_Service BETWEEN '2026-01-01' AND '2026-12-31';

-- Final Integrity Confirmation
SELECT
    (SELECT COUNT(*) FROM Plan) AS Plan_Rows,
    (SELECT COUNT(*) FROM Procedure_Code) AS Procedure_Code_Rows,
    (SELECT COUNT(*) FROM Plan_Procedure) AS Plan_Procedure_Rows,
    (SELECT COUNT(*) FROM Member) AS Member_Rows,
    (SELECT COUNT(*) FROM Claim) AS Claim_Rows,
    (
        (SELECT COUNT(*) FROM Plan) +
        (SELECT COUNT(*) FROM Procedure_Code) +
        (SELECT COUNT(*) FROM Plan_Procedure) +
        (SELECT COUNT(*) FROM Member) +
        (SELECT COUNT(*) FROM Claim)
    ) AS FINAL_VERIFY_TOTAL_ROWS;
