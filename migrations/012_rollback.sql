-- Migration 012 Rollback: Remove Telehealth Consultations Schema
-- Target: appointments table

ALTER TABLE appointments
    DROP COLUMN IF EXISTS consultation_status,
    DROP COLUMN IF EXISTS consultation_room_id,
    DROP COLUMN IF EXISTS consultation_started_at,
    DROP COLUMN IF EXISTS consultation_ended_at;
