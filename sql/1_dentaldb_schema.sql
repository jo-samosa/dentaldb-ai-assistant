-- ============================================================================
-- ITEC 5020 - Week 8 Assignment: Import Data Set and Populate the Database
-- Script 1: Finalized Five-Table DentalDB Relational Schema (MySQL 8.0)
-- Author: Jo Samosa
-- Alignment: Matches Week 6 Finalized Figure 1 ERD (3NF, Privacy-by-Design)
-- ============================================================================

CREATE DATABASE IF NOT EXISTS DentalDB
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE DentalDB;

-- Drop tables in strict child-to-parent reverse dependency order for clean rebuilds
DROP TABLE IF EXISTS Claim;
DROP TABLE IF EXISTS Member;
DROP TABLE IF EXISTS Plan_Procedure;
DROP TABLE IF EXISTS Procedure_Code;
DROP TABLE IF EXISTS Plan;

-- ============================================================================
-- LAYER 1: NON-PHI POLICY & BENEFIT REFERENCE TABLES
-- ============================================================================

-- 1. Plan Table: Stores dental benefit plan tiers, annual maximums, and deductibles
CREATE TABLE Plan (
    Plan_ID INT PRIMARY KEY,
    Plan_Name VARCHAR(100) NOT NULL,
    Annual_Maximum DECIMAL(10,2) NOT NULL,
    Deductible_Amount DECIMAL(10,2) NOT NULL,
    CONSTRAINT chk_plan_annual_max CHECK (Annual_Maximum >= 0.00),
    CONSTRAINT chk_plan_deductible CHECK (Deductible_Amount >= 0.00)
) ENGINE=InnoDB;

-- 2. Procedure_Code Table: Standardized ADA/CDT dental procedure catalog
CREATE TABLE Procedure_Code (
    CDT_Code VARCHAR(10) PRIMARY KEY,
    Procedure_Description VARCHAR(500) NOT NULL,
    Service_Category VARCHAR(50) NOT NULL,
    CONSTRAINT chk_proc_category CHECK (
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

-- 3. Plan_Procedure Bridge Table: Plan-specific insurer coinsurance, frequency limits, and deductible rules
-- Standard_Coinsurance represents the Insurer Share (0.00% to 100.00%).
-- Annual_Frequency_Limit NULL indicates no annual frequency cap for that procedure.
CREATE TABLE Plan_Procedure (
    Plan_ID INT NOT NULL,
    CDT_Code VARCHAR(10) NOT NULL,
    Standard_Coinsurance DECIMAL(10,2) NOT NULL,
    Annual_Frequency_Limit INT NULL,
    Deductible_Applies BOOLEAN NOT NULL,
    PRIMARY KEY (Plan_ID, CDT_Code),
    CONSTRAINT chk_pp_coinsurance CHECK (Standard_Coinsurance >= 0.00 AND Standard_Coinsurance <= 100.00),
    CONSTRAINT chk_pp_freq_limit CHECK (Annual_Frequency_Limit IS NULL OR Annual_Frequency_Limit > 0),
    CONSTRAINT fk_pp_plan FOREIGN KEY (Plan_ID)
        REFERENCES Plan(Plan_ID)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,
    CONSTRAINT fk_pp_procedure FOREIGN KEY (CDT_Code)
        REFERENCES Procedure_Code(CDT_Code)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ============================================================================
-- LAYER 2: PHI-RESTRICTED MEMBER & CLAIMS TABLES (SYNTHETIC DATA ONLY)
-- ============================================================================

-- 4. Member Table: Minimal synthetic member identity linked to active dental plan
CREATE TABLE Member (
    Member_ID INT PRIMARY KEY,
    First_Name VARCHAR(50) NOT NULL,
    Last_Name VARCHAR(50) NOT NULL,
    Plan_ID INT NOT NULL,
    CONSTRAINT fk_member_plan FOREIGN KEY (Plan_ID)
        REFERENCES Plan(Plan_ID)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 5. Claim Table: Procedure-level dental claim records with financial amounts and denial codes
CREATE TABLE Claim (
    Claim_ID INT PRIMARY KEY,
    Member_ID INT NOT NULL,
    CDT_Code VARCHAR(10) NOT NULL,
    Date_Of_Service DATE NOT NULL,
    Claim_Status VARCHAR(30) NOT NULL,
    Billed_Amount DECIMAL(10,2) NOT NULL,
    Plan_Paid_Amount DECIMAL(10,2) NOT NULL,
    Denial_Reason_Code VARCHAR(50) NULL,
    CONSTRAINT chk_claim_status CHECK (Claim_Status IN ('Approved', 'Pending', 'Denied')),
    CONSTRAINT chk_claim_billed CHECK (Billed_Amount >= 0.00),
    CONSTRAINT chk_claim_paid CHECK (Plan_Paid_Amount >= 0.00 AND Plan_Paid_Amount <= Billed_Amount),
    CONSTRAINT chk_claim_status_logic CHECK (
        (Claim_Status = 'Denied' AND Plan_Paid_Amount = 0.00 AND Denial_Reason_Code IS NOT NULL) OR
        (Claim_Status = 'Pending' AND Plan_Paid_Amount = 0.00 AND Denial_Reason_Code IS NULL) OR
        (Claim_Status = 'Approved' AND Denial_Reason_Code IS NULL)
    ),
    INDEX idx_claim_member_fk (Member_ID),
    CONSTRAINT fk_claim_member FOREIGN KEY (Member_ID)
        REFERENCES Member(Member_ID)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,
    CONSTRAINT fk_claim_procedure FOREIGN KEY (CDT_Code)
        REFERENCES Procedure_Code(CDT_Code)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB;

-- Verify all five tables were created
SHOW TABLES;
