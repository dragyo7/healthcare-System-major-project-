-- Rollback 016: Remove the pregnancy and kidney function columns
-- Refuses while any value is stored, so clinical data is never silently dropped.

SET @col_exists = (
    SELECT COUNT(*) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'patients' AND column_name = 'pregnancy_status'
);
SET @sql_count = IF(@col_exists > 0,
    "SELECT COUNT(*) INTO @stored FROM patients WHERE pregnancy_status IS NOT NULL OR egfr IS NOT NULL",
    "SELECT 0 INTO @stored");
PREPARE stmt_count FROM @sql_count;
EXECUTE stmt_count;
DEALLOCATE PREPARE stmt_count;

SET @sql_drop = IF(@stored > 0,
    -- SIGNAL cannot be prepared; this fails on purpose, and the missing table's name is the reason
    "SELECT * FROM rollback_016_refused__patients_hold_pregnancy_or_egfr",
    IF(@col_exists > 0,
       "ALTER TABLE patients DROP COLUMN pregnancy_status, DROP COLUMN pregnancy_recorded_at, DROP COLUMN egfr, DROP COLUMN egfr_recorded_at",
       "SELECT 1"));
PREPARE stmt_drop FROM @sql_drop;
EXECUTE stmt_drop;
DEALLOCATE PREPARE stmt_drop;
