-- Migration 012: Add Telehealth Consultations Schema to Appointments
-- Target: appointments table
-- Adds:
-- 1. consultation_status ENUM('not_started', 'in_progress', 'completed') DEFAULT 'not_started'
-- 2. consultation_room_id VARCHAR(128) NULL
-- 3. consultation_started_at DATETIME NULL
-- 4. consultation_ended_at DATETIME NULL
-- 5. Index on consultation_room_id

ALTER TABLE appointments
    ADD COLUMN consultation_status ENUM('not_started', 'in_progress', 'completed') NOT NULL DEFAULT 'not_started',
    ADD COLUMN consultation_room_id VARCHAR(128) NULL,
    ADD COLUMN consultation_started_at DATETIME NULL,
    ADD COLUMN consultation_ended_at DATETIME NULL;
