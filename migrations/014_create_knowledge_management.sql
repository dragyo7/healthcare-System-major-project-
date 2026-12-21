-- Migration 014: Knowledge Management module (DEC-089)
-- Additive only: four new tables and one new value in users.role. No existing row or column changes.
-- 1. users.role gains 'pharmacist': a staff account with no access to patient records (every EHR route checks its own role).
-- 2. knowledge_permission_grants: explicit knowledge.* permissions on approved staff accounts, with review scope.
-- 3. knowledge_proposals: drafts, reviews and publication state; drafts are files the answerer never reads.
-- 4. knowledge_versions: each release and rollback, with a hash of its inputs.
-- 5. knowledge_audit_log: one row per action; the application only inserts.

ALTER TABLE users MODIFY COLUMN role ENUM('doctor', 'patient', 'receptionist', 'pharmacist') NOT NULL;

CREATE TABLE knowledge_permission_grants (
    grant_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    permission ENUM('knowledge.contribute', 'knowledge.review', 'knowledge.publish', 'knowledge.manage_sources', 'knowledge.rollback') NOT NULL,
    review_scope ENUM('clinical', 'pharmaceutical') NULL,
    qualification VARCHAR(255) NULL,
    granted_by VARCHAR(100) NOT NULL,
    granted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    revoked_at TIMESTAMP NULL,
    revoked_by VARCHAR(100) NULL,
    INDEX idx_kgrant_user (user_id, revoked_at),
    CONSTRAINT fk_kgrant_user FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE knowledge_proposals (
    proposal_id INT AUTO_INCREMENT PRIMARY KEY,
    kind ENUM('source', 'medicine_alias') NOT NULL,
    review_scope ENUM('clinical', 'pharmaceutical') NOT NULL,
    title VARCHAR(255) NOT NULL,
    payload JSON NOT NULL,
    draft_summary JSON NULL,
    validation JSON NULL,
    status ENUM('draft', 'submitted', 'approved', 'rejected', 'published', 'withdrawn', 'rolled_back') NOT NULL DEFAULT 'draft',
    -- Contributor, reviewer and publisher are recorded separately, each with its own time (three different people).
    created_by INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    submitted_at TIMESTAMP NULL,
    reviewed_by INT NULL,
    review_note TEXT NULL,
    reviewed_at TIMESTAMP NULL,
    published_by INT NULL,
    published_at TIMESTAMP NULL,
    published_version INT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_kprop_status (status),
    CONSTRAINT fk_kprop_author FOREIGN KEY (created_by) REFERENCES users(user_id),
    CONSTRAINT fk_kprop_reviewer FOREIGN KEY (reviewed_by) REFERENCES users(user_id),
    CONSTRAINT fk_kprop_publisher FOREIGN KEY (published_by) REFERENCES users(user_id)
);

CREATE TABLE knowledge_versions (
    version INT PRIMARY KEY,
    action ENUM('baseline', 'publish', 'rollback', 'emergency_rollback') NOT NULL,
    performed_by INT NULL,
    reason TEXT NULL,
    proposal_ids JSON NULL,
    rolled_back_to INT NULL,
    inputs_sha256 CHAR(64) NOT NULL,
    total_chunks INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE knowledge_audit_log (
    audit_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    actor_user_id INT NULL,
    actor_label VARCHAR(100) NOT NULL,
    action VARCHAR(50) NOT NULL,
    proposal_id INT NULL,
    version INT NULL,
    outcome ENUM('success', 'refused', 'failed') NOT NULL,
    details JSON NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_kaudit_time (created_at)
);
