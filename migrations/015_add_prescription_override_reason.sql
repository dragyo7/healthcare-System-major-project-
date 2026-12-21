-- Migration 015: Clinician-only safety override reason (DEC-096)
-- Target: prescriptions
-- Safe, additive migration. The override justification moves out of patient-visible notes into its own column.
-- Existing rows are not rewritten; patient-facing reads strip the old "[CLINICIAN OVERRIDE: ...]" note prefix.

SET @col_exists = (
    SELECT COUNT(*) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'prescriptions' AND column_name = 'safety_override_reason'
);
SET @sql_col = IF(
    @col_exists > 0,
    "SELECT 1",
    "ALTER TABLE prescriptions ADD COLUMN safety_override_reason TEXT NULL DEFAULT NULL AFTER notes"
);
PREPARE stmt_col FROM @sql_col;
EXECUTE stmt_col;
DEALLOCATE PREPARE stmt_col;
