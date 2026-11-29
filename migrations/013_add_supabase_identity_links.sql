-- Migration 013: Audited Supabase Identity Links, Account Disablement & Auth Audit Log
-- Target: users, supabase_identity_links, supabase_identity_audit_log
-- Safe, additive migration preserving all existing clinical and auth records.

-- 1. Add account_status and disabled_at to users if missing
SET @acc_col_exists = (
    SELECT COUNT(*) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'users' AND column_name = 'account_status'
);
SET @sql_acc = IF(
    @acc_col_exists > 0,
    "SELECT 1",
    "ALTER TABLE users ADD COLUMN account_status ENUM('active', 'disabled') NOT NULL DEFAULT 'active' AFTER staff_status"
);
PREPARE stmt_acc FROM @sql_acc;
EXECUTE stmt_acc;
DEALLOCATE PREPARE stmt_acc;

SET @dis_col_exists = (
    SELECT COUNT(*) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'users' AND column_name = 'disabled_at'
);
SET @sql_dis = IF(
    @dis_col_exists > 0,
    "SELECT 1",
    "ALTER TABLE users ADD COLUMN disabled_at TIMESTAMP NULL DEFAULT NULL AFTER account_status"
);
PREPARE stmt_dis FROM @sql_dis;
EXECUTE stmt_dis;
DEALLOCATE PREPARE stmt_dis;

-- 2. Explicit audited association between verified Supabase user IDs and MySQL users
CREATE TABLE IF NOT EXISTS supabase_identity_links (
    link_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    supabase_user_id VARCHAR(64) NOT NULL,
    provider VARCHAR(32) NOT NULL DEFAULT 'google',
    linked_email VARCHAR(255) NOT NULL,
    link_method ENUM('authenticated_link', 'activation_invite') NOT NULL,
    linked_by_user_id INT NULL,
    activation_id INT NULL,
    status ENUM('active', 'revoked') NOT NULL DEFAULT 'active',
    active_flag TINYINT(1) NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    revoked_at TIMESTAMP NULL DEFAULT NULL,
    last_login_at TIMESTAMP NULL DEFAULT NULL,
    CONSTRAINT fk_sb_link_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_sb_link_actor FOREIGN KEY (linked_by_user_id) REFERENCES users(user_id) ON DELETE SET NULL,
    CONSTRAINT fk_sb_link_activation FOREIGN KEY (activation_id) REFERENCES account_activations(activation_id) ON DELETE SET NULL,
    UNIQUE KEY uq_active_supabase_user_id (supabase_user_id, active_flag),
    UNIQUE KEY uq_active_user_provider (user_id, provider, active_flag),
    INDEX idx_sb_link_user (user_id),
    INDEX idx_sb_link_sb_uid (supabase_user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 3. Immutable audit log for Supabase identity linking, logins, rejections, and unlinking
CREATE TABLE IF NOT EXISTS supabase_identity_audit_log (
    audit_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    supabase_user_id VARCHAR(64) NULL,
    provider VARCHAR(32) NOT NULL DEFAULT 'google',
    event_type VARCHAR(64) NOT NULL,
    outcome ENUM('allowed', 'rejected') NOT NULL,
    reason VARCHAR(255) NULL,
    ip_address VARCHAR(64) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_sb_audit_user (user_id),
    INDEX idx_sb_audit_sb_uid (supabase_user_id),
    INDEX idx_sb_audit_event (event_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
