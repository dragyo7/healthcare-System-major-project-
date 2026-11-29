-- Rollback 013: Remove Audited Supabase Identity Links, Audit Log, and User Account Status Columns

DROP TABLE IF EXISTS supabase_identity_audit_log;
DROP TABLE IF EXISTS supabase_identity_links;

SET @dis_col_exists = (
    SELECT COUNT(*) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'users' AND column_name = 'disabled_at'
);
SET @sql_dis = IF(@dis_col_exists > 0, "ALTER TABLE users DROP COLUMN disabled_at", "SELECT 1");
PREPARE stmt_dis FROM @sql_dis;
EXECUTE stmt_dis;
DEALLOCATE PREPARE stmt_dis;

SET @acc_col_exists = (
    SELECT COUNT(*) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'users' AND column_name = 'account_status'
);
SET @sql_acc = IF(@acc_col_exists > 0, "ALTER TABLE users DROP COLUMN account_status", "SELECT 1");
PREPARE stmt_acc FROM @sql_acc;
EXECUTE stmt_acc;
DEALLOCATE PREPARE stmt_acc;
