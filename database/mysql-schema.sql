-- Account and planner bootstrap for a new installation. Existing tables are preserved.
CREATE DATABASE IF NOT EXISTS orenza_ai_tutor CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE orenza_ai_tutor;
CREATE TABLE IF NOT EXISTS users (
  user_id INT AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(100) NOT NULL,
  email VARCHAR(150) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  auth_version INT NOT NULL DEFAULT 0
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS sessions (
  token CHAR(64) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
  user_id INT NOT NULL,
  expires BIGINT NOT NULL,
  auth_version INT NOT NULL DEFAULT 0,
  INDEX sessions_expiry (expires),
  FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS password_reset_tokens (
  token_hash CHAR(64) PRIMARY KEY,
  user_id INT NOT NULL,
  expires_at DATETIME NOT NULL,
  used_at DATETIME DEFAULT NULL,
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX password_reset_user (user_id),
  FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;
-- Planner tables for a fresh installation. Existing tables are preserved.
CREATE TABLE IF NOT EXISTS subjects (
  subject_id INT AUTO_INCREMENT PRIMARY KEY,
  subject_name VARCHAR(150) NOT NULL,
  semester INT NULL
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS study_tasks (
  task_id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  subject_id INT NULL,
  task_title VARCHAR(150) NOT NULL,
  task_description TEXT,
  scheduled_date DATE NOT NULL,
  duration_minutes INT NOT NULL DEFAULT 30,
  status VARCHAR(20) NOT NULL DEFAULT 'Pending',
  scheduled_time TIME NOT NULL DEFAULT '09:00:00',
  priority VARCHAR(20) NOT NULL DEFAULT 'Medium',
  INDEX study_tasks_user_schedule (user_id, scheduled_date, scheduled_time),
  FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
  FOREIGN KEY (subject_id) REFERENCES subjects(subject_id) ON DELETE SET NULL
) ENGINE=InnoDB;
INSERT INTO subjects (subject_name, semester)
SELECT 'General Study', NULL FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM subjects WHERE subject_name = 'General Study');
