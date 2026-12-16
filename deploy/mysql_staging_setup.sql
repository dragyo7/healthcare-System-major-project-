-- Private Synthetic Staging MySQL Setup (MySQL 8.0)
-- Run ONLY with an administrative MySQL account before running scripts/run_staging_migrations.js.
-- Replace placeholder passwords in your secret store / command session; never commit real passwords.

CREATE DATABASE IF NOT EXISTS `rag_healthcare_staging`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;

-- 1. Least-privilege runtime account for Express EHR Gateway
-- Strictly DML only (SELECT, INSERT, UPDATE, DELETE) on rag_healthcare_staging.
-- Zero access to rag_healthcare, rag_healthcare_test, mysql.*, DROP, ALTER, or GRANT.
CREATE USER IF NOT EXISTS 'cdss_staging_app'@'127.0.0.1'
  IDENTIFIED BY 'REPLACE_WITH_STRONG_STAGING_APP_PASSWORD';

GRANT SELECT, INSERT, UPDATE, DELETE
  ON `rag_healthcare_staging`.*
  TO 'cdss_staging_app'@'127.0.0.1';

-- 2. Separate privileged schema-migration account (used only during deployment maintenance)
CREATE USER IF NOT EXISTS 'cdss_staging_migrator'@'127.0.0.1'
  IDENTIFIED BY 'REPLACE_WITH_STRONG_STAGING_MIGRATOR_PASSWORD';

GRANT ALL PRIVILEGES
  ON `rag_healthcare_staging`.*
  TO 'cdss_staging_migrator'@'127.0.0.1';

FLUSH PRIVILEGES;
