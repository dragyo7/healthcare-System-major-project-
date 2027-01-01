-- Migration 017: When a doctor recorded that a prescribed medicine was stopped, and which doctor (DEC-116)
-- Target: prescription_medicines
-- Safe, additive migration. NULL means nobody recorded a stop, so the medicine is still checked.

SET @col_exists = (
    SELECT COUNT(*) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'prescription_medicines' AND column_name = 'stopped_on'
);
SET @sql_col = IF(
    @col_exists > 0,
    "SELECT 1",
    "ALTER TABLE prescription_medicines
        ADD COLUMN stopped_on DATE NULL DEFAULT NULL,
        ADD COLUMN stopped_by_doctor_id INT NULL DEFAULT NULL"
);
PREPARE stmt_col FROM @sql_col;
EXECUTE stmt_col;
DEALLOCATE PREPARE stmt_col;
