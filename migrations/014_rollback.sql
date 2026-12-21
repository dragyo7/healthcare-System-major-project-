-- Rollback for Migration 014. Fails while any pharmacist account exists (MySQL refuses to drop an ENUM value
-- still in use), so no account is silently changed. Knowledge history is dropped: back it up first.
ALTER TABLE users MODIFY COLUMN role ENUM('doctor', 'patient', 'receptionist') NOT NULL;
DROP TABLE IF EXISTS knowledge_audit_log;
DROP TABLE IF EXISTS knowledge_versions;
DROP TABLE IF EXISTS knowledge_proposals;
DROP TABLE IF EXISTS knowledge_permission_grants;
