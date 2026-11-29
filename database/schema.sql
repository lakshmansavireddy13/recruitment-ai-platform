-- =====================================================
-- AI-Powered Recruitment & Resume Intelligence Platform
-- MySQL 8.0 schema
-- =====================================================

DROP DATABASE IF EXISTS recruitment_ai;
CREATE DATABASE recruitment_ai
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;
USE recruitment_ai;

-- 1. USERS: one row per login account
CREATE TABLE users (
    id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    email         VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role          ENUM('admin', 'recruiter', 'candidate') NOT NULL,
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 2. CANDIDATES: profile details (one-to-one with users)
CREATE TABLE candidates (
    id               INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id          INT UNSIGNED NOT NULL UNIQUE,
    full_name        VARCHAR(150) NOT NULL,
    phone            VARCHAR(20),
    location         VARCHAR(120),
    headline         VARCHAR(200),
    degree           VARCHAR(150),
    institution      VARCHAR(200),
    graduation_year  SMALLINT UNSIGNED,
    experience_years DECIMAL(4,1) NOT NULL DEFAULT 0,
    created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_candidates_user
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 3. RECRUITERS: profile details (one-to-one with users)
CREATE TABLE recruiters (
    id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id      INT UNSIGNED NOT NULL UNIQUE,
    full_name    VARCHAR(150) NOT NULL,
    company_name VARCHAR(200) NOT NULL,
    designation  VARCHAR(120),
    phone        VARCHAR(20),
    created_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_recruiters_user
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 4. SKILLS: master list, each skill stored once
CREATE TABLE skills (
    id   INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(80) NOT NULL UNIQUE
) ENGINE=InnoDB;

-- 5. JOBS: postings created by recruiters
CREATE TABLE jobs (
    id             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    recruiter_id   INT UNSIGNED NOT NULL,
    title          VARCHAR(200) NOT NULL,
    description    TEXT NOT NULL,
    location       VARCHAR(120),
    job_type       ENUM('full_time', 'part_time', 'internship', 'contract')
                   NOT NULL DEFAULT 'full_time',
    min_experience DECIMAL(4,1) NOT NULL DEFAULT 0,
    max_experience DECIMAL(4,1),
    status         ENUM('open', 'closed', 'draft') NOT NULL DEFAULT 'open',
    created_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                   ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_jobs_recruiter
        FOREIGN KEY (recruiter_id) REFERENCES recruiters(id) ON DELETE CASCADE,
    CONSTRAINT chk_experience
        CHECK (max_experience IS NULL OR max_experience >= min_experience)
) ENGINE=InnoDB;

-- 6. JOB_SKILLS: junction table, jobs <-> skills (many-to-many)
CREATE TABLE job_skills (
    job_id      INT UNSIGNED NOT NULL,
    skill_id    INT UNSIGNED NOT NULL,
    is_required BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (job_id, skill_id),
    CONSTRAINT fk_jobskills_job
        FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
    CONSTRAINT fk_jobskills_skill
        FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 7. RESUMES: uploaded files and parsed text
CREATE TABLE resumes (
    id                INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    candidate_id      INT UNSIGNED NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    stored_filename   VARCHAR(255) NOT NULL UNIQUE,
    file_size_bytes   INT UNSIGNED NOT NULL,
    extracted_text    LONGTEXT,
    parsed_name       VARCHAR(150),
    parsed_email      VARCHAR(255),
    parsed_phone      VARCHAR(30),
    education_text    TEXT,
    experience_text   TEXT,
    uploaded_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_resumes_candidate
        FOREIGN KEY (candidate_id) REFERENCES candidates(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 8. EXTRACTED_SKILLS: skills detected in a resume (many-to-many)
CREATE TABLE extracted_skills (
    resume_id INT UNSIGNED NOT NULL,
    skill_id  INT UNSIGNED NOT NULL,
    PRIMARY KEY (resume_id, skill_id),
    CONSTRAINT fk_extskills_resume
        FOREIGN KEY (resume_id) REFERENCES resumes(id) ON DELETE CASCADE,
    CONSTRAINT fk_extskills_skill
        FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 9. APPLICATIONS: a candidate applying to a job with a chosen resume
CREATE TABLE applications (
    id                  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    candidate_id        INT UNSIGNED NOT NULL,
    job_id              INT UNSIGNED NOT NULL,
    resume_id           INT UNSIGNED NOT NULL,
    status              ENUM('applied', 'under_review', 'shortlisted', 'rejected')
                        NOT NULL DEFAULT 'applied',
    keyword_match_score DECIMAL(5,2),
    recruiter_notes     TEXT,
    applied_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status_updated_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                        ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_one_application_per_job (candidate_id, job_id),
    CONSTRAINT fk_app_candidate
        FOREIGN KEY (candidate_id) REFERENCES candidates(id) ON DELETE CASCADE,
    CONSTRAINT fk_app_job
        FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
    CONSTRAINT fk_app_resume
        FOREIGN KEY (resume_id) REFERENCES resumes(id) ON DELETE RESTRICT,
    CONSTRAINT chk_score
        CHECK (keyword_match_score IS NULL
               OR keyword_match_score BETWEEN 0 AND 100)
) ENGINE=InnoDB;

-- 10. RESUME_ANALYSIS: AI-generated analysis (clearly separate from keyword score)
CREATE TABLE resume_analysis (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    resume_id       INT UNSIGNED NOT NULL,
    job_id          INT UNSIGNED,
    strengths       JSON,
    missing_skills  JSON,
    suggestions     JSON,
    summary         TEXT,
    model_name      VARCHAR(100),
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_analysis_resume
        FOREIGN KEY (resume_id) REFERENCES resumes(id) ON DELETE CASCADE,
    CONSTRAINT fk_analysis_job
        FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- 11. INTERVIEW_QUESTIONS: AI-generated questions for a job
CREATE TABLE interview_questions (
    id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    job_id        INT UNSIGNED NOT NULL,
    candidate_id  INT UNSIGNED,
    difficulty    ENUM('beginner', 'intermediate', 'advanced') NOT NULL,
    question_text TEXT NOT NULL,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_questions_job
        FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
    CONSTRAINT fk_questions_candidate
        FOREIGN KEY (candidate_id) REFERENCES candidates(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- INDEXES: speed up the lookups we'll do most often
CREATE INDEX idx_jobs_status ON jobs(status);
CREATE INDEX idx_app_job_status ON applications(job_id, status);
CREATE INDEX idx_resumes_candidate ON resumes(candidate_id);