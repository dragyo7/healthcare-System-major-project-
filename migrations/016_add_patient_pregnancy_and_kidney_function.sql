-- Migration 016: Pregnancy status and kidney function, used by the prescription screen (DEC-110)
-- Target: patients
-- Safe, additive migration. NULL means never recorded, which the screen reports; it is never read as normal.

SET @col_exists = (
    SELECT COUNT(*) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'patients' AND column_name = 'pregnancy_status'
);
SET @sql_col = IF(
    @col_exists > 0,
    "SELECT 1",
    "ALTER TABLE patients
        ADD COLUMN pregnancy_status ENUM('not_pregnant', 'pregnant', 'breastfeeding') NULL DEFAULT NULL,
        ADD COLUMN pregnancy_recorded_at DATE NULL DEFAULT NULL,
        ADD COLUMN egfr DECIMAL(4,1) NULL DEFAULT NULL,
        ADD COLUMN egfr_recorded_at DATE NULL DEFAULT NULL"
);
PREPARE stmt_col FROM @sql_col;
EXECUTE stmt_col;
DEALLOCATE PREPARE stmt_col;
