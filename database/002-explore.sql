-- Run against the existing Orenza database. Startup applies the same additive migration.
CREATE TABLE IF NOT EXISTS orenza_resources (
  user_id INT NOT NULL,
  kind VARCHAR(16) NOT NULL,
  id CHAR(32) NOT NULL,
  title VARCHAR(160) NOT NULL,
  payload MEDIUMTEXT NOT NULL,
  updated_ms BIGINT NOT NULL,
  PRIMARY KEY (user_id, kind, id),
  FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS orenza_practice_quizzes (
  user_id INT NOT NULL,
  id CHAR(32) NOT NULL,
  title VARCHAR(160) NOT NULL,
  questions MEDIUMTEXT NOT NULL,
  answers MEDIUMTEXT NOT NULL,
  created_ms BIGINT NOT NULL,
  submitted_ms BIGINT,
  PRIMARY KEY (user_id, id),
  FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS orenza_arena_rooms (
  code CHAR(10) PRIMARY KEY,
  host_id INT NOT NULL,
  topic VARCHAR(160) NOT NULL,
  config TEXT NOT NULL,
  created_ms BIGINT NOT NULL,
  FOREIGN KEY (host_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS orenza_arena_players (
  code CHAR(10) NOT NULL,
  user_id INT NOT NULL,
  alias VARCHAR(32) NOT NULL,
  ready INT NOT NULL DEFAULT 0,
  seen_ms BIGINT NOT NULL,
  PRIMARY KEY (code, user_id),
  FOREIGN KEY (code) REFERENCES orenza_arena_rooms(code) ON DELETE CASCADE,
  FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS orenza_arena_matches (
  code CHAR(10) NOT NULL,
  id CHAR(32) NOT NULL,
  start_ms BIGINT NOT NULL,
  round_seconds INT NOT NULL,
  paper MEDIUMTEXT NOT NULL,
  roster TEXT NOT NULL,
  PRIMARY KEY (code, id),
  FOREIGN KEY (code) REFERENCES orenza_arena_rooms(code) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS orenza_arena_answers (
  code CHAR(10) NOT NULL,
  match_id CHAR(32) NOT NULL,
  user_id INT NOT NULL,
  question_index INT NOT NULL,
  answer_index INT NOT NULL,
  score INT NOT NULL,
  PRIMARY KEY (code, match_id, user_id, question_index),
  FOREIGN KEY (code, match_id) REFERENCES orenza_arena_matches(code, id) ON DELETE CASCADE,
  FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);
