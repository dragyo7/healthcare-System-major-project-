-- Rollback 017: Remove the stopped-medicine columns
-- Refuses while any stop is recorded, so clinical data is never silently dropped.

SET @col_exists = (
    SELECT COUNT(*) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'prescription_medicines' AND column_name = 'stopped_on'
);
SET @sql_count = IF(@col_exists > 0,
    "SELECT COUNT(*) INTO @stored FROM prescription_medicines WHERE stopped_on IS NOT NULL",
    "SELECT 0 INTO @stored");
PREPARE stmt_count FROM @sql_count;
EXECUTE stmt_count;
DEALLOCATE PREPARE stmt_count;

SET @sql_drop = IF(@stored > 0,
    -- SIGNAL cannot be prepared; this fails on purpose, and the missing table's name is the reason
    "SELECT * FROM rollback_017_refused__medicines_are_recorded_as_stopped",
    IF(@col_exists > 0, "ALTER TABLE prescription_medicines DROP COLUMN stopped_on, DROP COLUMN stopped_by_doctor_id", "SELECT 1"));
PREPARE stmt_drop FROM @sql_drop;
EXECUTE stmt_drop;
DEALLOCATE PREPARE stmt_drop;
