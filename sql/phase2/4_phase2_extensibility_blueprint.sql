-- ============================================================================
-- DentalDB Phase 2 Extensibility Blueprint (Planned for ITEC 5025)
-- Author: Jo Samosa
-- Purpose: Non-destructive seven-table 3NF upgrade path adding:
--   6. Member_Enrollment (temporal bridge table for multi-year plan history)
--   7. Claim_Line (header-detail separation for multi-procedure visits)
-- Note: Isolated in DentalDB_Phase2_Blueprint so Phase 1 DentalDB stays intact.
-- ============================================================================

CREATE DATABASE IF NOT EXISTS DentalDB_Phase2_Blueprint
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE DentalDB_Phase2_Blueprint;

DROP TABLE IF EXISTS Claim_Line;
DROP TABLE IF EXISTS Claim;
DROP TABLE IF EXISTS Member_Enrollment;
DROP TABLE IF EXISTS Member;
DROP TABLE IF EXISTS Plan_Procedure;
DROP TABLE IF EXISTS Procedure_Code;
DROP TABLE IF EXISTS Plan;

-- ============================================================================
-- LAYER 1: NON-PHI POLICY & BENEFIT REFERENCE TABLES (UNCHANGED CORE LOGIC)
-- ============================================================================

CREATE TABLE Plan (
    Plan_ID INT PRIMARY KEY,
    Plan_Name VARCHAR(100) NOT NULL,
    Annual_Maximum DECIMAL(10,2) NOT NULL,
    Deductible_Amount DECIMAL(10,2) NOT NULL,
    CONSTRAINT chk_p2_plan_max CHECK (Annual_Maximum >= 0.00),
    CONSTRAINT chk_p2_plan_ded CHECK (Deductible_Amount >= 0.00)
) ENGINE=InnoDB;

CREATE TABLE Procedure_Code (
    CDT_Code VARCHAR(10) PRIMARY KEY,
    Procedure_Description VARCHAR(500) NOT NULL,
    Service_Category VARCHAR(50) NOT NULL,
    CONSTRAINT chk_p2_proc_category CHECK (
        Service_Category IN (
            'Preventive',
            'Diagnostic',
            'Restorative',
            'Endodontics',
            'Periodontics',
            'Prosthodontics'
        )
    )
) ENGINE=InnoDB;

CREATE TABLE Plan_Procedure (
    Plan_ID INT NOT NULL,
    CDT_Code VARCHAR(10) NOT NULL,
    Standard_Coinsurance DECIMAL(10,2) NOT NULL,
    Annual_Frequency_Limit INT NULL,
    Deductible_Applies BOOLEAN NOT NULL,
    PRIMARY KEY (Plan_ID, CDT_Code),
    CONSTRAINT chk_p2_pp_coins CHECK (Standard_Coinsurance >= 0.00 AND Standard_Coinsurance <= 100.00),
    CONSTRAINT chk_p2_pp_freq CHECK (Annual_Frequency_Limit IS NULL OR Annual_Frequency_Limit > 0),
    CONSTRAINT fk_p2_pp_plan FOREIGN KEY (Plan_ID)
        REFERENCES Plan(Plan_ID) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_p2_pp_proc FOREIGN KEY (CDT_Code)
        REFERENCES Procedure_Code(CDT_Code) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ============================================================================
-- LAYER 2: PHI-RESTRICTED MEMBER, ENROLLMENT & MULTI-LINE CLAIMS (SYNTHETIC)
-- ============================================================================

-- Plan_ID is removed from Member and managed temporally in Member_Enrollment
CREATE TABLE Member (
    Member_ID INT PRIMARY KEY,
    First_Name VARCHAR(50) NOT NULL,
    Last_Name VARCHAR(50) NOT NULL
) ENGINE=InnoDB;

-- Table #6: Temporal bridge resolving Member (1..N) <-> Plan across benefit years
CREATE TABLE Member_Enrollment (
    Enrollment_ID INT PRIMARY KEY,
    Member_ID INT NOT NULL,
    Plan_ID INT NOT NULL,
    Effective_Date DATE NOT NULL,
    Termination_Date DATE NULL, -- NULL indicates currently active enrollment
    CONSTRAINT chk_p2_enroll_dates CHECK (
        Termination_Date IS NULL OR Termination_Date >= Effective_Date
    ),
    INDEX idx_p2_enroll_member_dates (Member_ID, Effective_Date, Termination_Date),
    CONSTRAINT fk_p2_enroll_member FOREIGN KEY (Member_ID)
        REFERENCES Member(Member_ID) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_p2_enroll_plan FOREIGN KEY (Plan_ID)
        REFERENCES Plan(Plan_ID) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

-- Visit-level Claim Header
CREATE TABLE Claim (
    Claim_ID INT PRIMARY KEY,
    Member_ID INT NOT NULL,
    Service_Date DATE NOT NULL,
    Submission_Date DATE NOT NULL,
    Claim_Status VARCHAR(30) NOT NULL,
    CONSTRAINT chk_p2_claim_dates CHECK (Submission_Date >= Service_Date),
    CONSTRAINT chk_p2_claim_status CHECK (Claim_Status IN ('Approved', 'Pending', 'Denied', 'Partially_Approved')),
    INDEX idx_p2_claim_member_date (Member_ID, Service_Date),
    CONSTRAINT fk_p2_claim_member FOREIGN KEY (Member_ID)
        REFERENCES Member(Member_ID) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

-- Table #7: Procedure-level Claim_Line Detail (Header-Detail Pattern)
CREATE TABLE Claim_Line (
    Claim_Line_ID INT PRIMARY KEY,
    Claim_ID INT NOT NULL,
    CDT_Code VARCHAR(10) NOT NULL,
    Billed_Amount DECIMAL(10,2) NOT NULL,
    Plan_Paid_Amount DECIMAL(10,2) NOT NULL,
    Line_Status VARCHAR(30) NOT NULL,
    Denial_Reason_Code VARCHAR(50) NULL,
    CONSTRAINT chk_p2_line_status CHECK (Line_Status IN ('Approved', 'Pending', 'Denied')),
    CONSTRAINT chk_p2_line_billed CHECK (Billed_Amount >= 0.00),
    CONSTRAINT chk_p2_line_paid CHECK (Plan_Paid_Amount >= 0.00 AND Plan_Paid_Amount <= Billed_Amount),
    CONSTRAINT chk_p2_line_logic CHECK (
        (Line_Status = 'Denied' AND Plan_Paid_Amount = 0.00 AND Denial_Reason_Code IS NOT NULL) OR
        (Line_Status = 'Pending' AND Plan_Paid_Amount = 0.00 AND Denial_Reason_Code IS NULL) OR
        (Line_Status = 'Approved' AND Denial_Reason_Code IS NULL)
    ),
    INDEX idx_p2_line_claim (Claim_ID),
    CONSTRAINT fk_p2_line_claim FOREIGN KEY (Claim_ID)
        REFERENCES Claim(Claim_ID) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_p2_line_proc FOREIGN KEY (CDT_Code)
        REFERENCES Procedure_Code(CDT_Code) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ============================================================================
-- REFERENCE PHASE 2 MULTI-HOP QUERY PATTERNS (DOCUMENTATION EXAMPLES)
-- ============================================================================
-- 1) Active Benefit Quote on a Target Service_Date:
--    SELECT m.Member_ID, p.Plan_Name, pp.CDT_Code, pc.Procedure_Description,
--           pp.Standard_Coinsurance, pp.Annual_Frequency_Limit, pp.Deductible_Applies
--    FROM Member m
--    JOIN Member_Enrollment me
--      ON m.Member_ID = me.Member_ID
--     AND :service_date >= me.Effective_Date
--     AND (me.Termination_Date IS NULL OR :service_date <= me.Termination_Date)
--    JOIN Plan p ON me.Plan_ID = p.Plan_ID
--    JOIN Plan_Procedure pp ON p.Plan_ID = pp.Plan_ID
--    JOIN Procedure_Code pc ON pp.CDT_Code = pc.CDT_Code
--    WHERE m.Member_ID = :verified_member_id;
--
-- 2) Multi-Line Claim Breakdown for a Single Verified Member:
--    SELECT c.Claim_ID, c.Service_Date, cl.Claim_Line_ID, cl.CDT_Code,
--           pc.Procedure_Description, cl.Line_Status, cl.Billed_Amount,
--           cl.Plan_Paid_Amount, cl.Denial_Reason_Code
--    FROM Claim c
--    JOIN Claim_Line cl ON c.Claim_ID = cl.Claim_ID
--    JOIN Procedure_Code pc ON cl.CDT_Code = pc.CDT_Code
--    WHERE c.Member_ID = :verified_member_id
--    ORDER BY c.Service_Date DESC, cl.Claim_Line_ID ASC;
