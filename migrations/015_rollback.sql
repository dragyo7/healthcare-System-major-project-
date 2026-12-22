-- Rollback 015: Remove prescriptions.safety_override_reason
-- Refuses while any override reason is stored, so the clinician audit trail is never silently dropped.

SET @col_exists = (
    SELECT COUNT(*) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'prescriptions' AND column_name = 'safety_override_reason'
);
SET @sql_count = IF(@col_exists > 0,
    "SELECT COUNT(*) INTO @stored FROM prescriptions WHERE safety_override_reason IS NOT NULL",
    "SELECT 0 INTO @stored");
PREPARE stmt_count FROM @sql_count;
EXECUTE stmt_count;
DEALLOCATE PREPARE stmt_count;

SET @sql_drop = IF(@stored > 0,
    -- SIGNAL cannot be prepared; this fails on purpose, and the missing table's name is the reason
    "SELECT * FROM rollback_015_refused__prescriptions_hold_safety_override_reasons",
    IF(@col_exists > 0, "ALTER TABLE prescriptions DROP COLUMN safety_override_reason", "SELECT 1"));
PREPARE stmt_drop FROM @sql_drop;
EXECUTE stmt_drop;
DEALLOCATE PREPARE stmt_drop;
