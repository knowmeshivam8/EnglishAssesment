-- English Speaking Assessment System
-- Database Schema

CREATE DATABASE IF NOT EXISTS english_assessment
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE english_assessment;

-- Sentences table
CREATE TABLE IF NOT EXISTS sentences (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sentence_text TEXT NOT NULL,
    difficulty ENUM('easy', 'medium', 'hard') DEFAULT 'easy',
    category VARCHAR(100) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- Insert predefined sentences
INSERT INTO sentences (sentence_text, difficulty) VALUES
    ('The weather is beautiful today.', 'easy'),
    ('I enjoy learning new technologies.', 'easy'),
    ('Artificial intelligence is changing the world.', 'medium'),
    ('Practice makes perfect.', 'easy'),
    ('I would like to improve my English speaking skills.', 'medium'),
    ('Reading books helps expand knowledge.', 'easy'),
    ('Success comes from consistent effort.', 'medium'),
    ('Communication is an important life skill.', 'medium'),
    ('Technology makes our lives easier.', 'easy'),
    ('Learning never stops.', 'easy')
ON DUPLICATE KEY UPDATE sentence_text = VALUES(sentence_text);

-- Attempts table
CREATE TABLE IF NOT EXISTS attempts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sentence_id INT NOT NULL,
    original_text TEXT NOT NULL,
    recognized_text TEXT NOT NULL,
    pronunciation_score DECIMAL(5,2) DEFAULT 0,
    accuracy_score DECIMAL(5,2) DEFAULT 0,
    grammar_score DECIMAL(5,2) DEFAULT 0,
    fluency_score DECIMAL(5,2) DEFAULT 0,
    overall_score DECIMAL(5,2) DEFAULT 0,
    feedback TEXT DEFAULT NULL,
    audio_filename VARCHAR(255) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (sentence_id) REFERENCES sentences(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- Index for performance
CREATE INDEX idx_attempts_created ON attempts(created_at);
CREATE INDEX idx_attempts_sentence ON attempts(sentence_id);