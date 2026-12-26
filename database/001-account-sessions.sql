-- Add login sessions to the existing database without replacing account records.
USE orenza_ai_tutor;
CREATE TABLE IF NOT EXISTS sessions (
  token CHAR(64) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
  user_id INT NOT NULL,
  expires BIGINT NOT NULL,
  auth_version INT NOT NULL DEFAULT 0,
  INDEX sessions_expiry (expires),
  FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;
