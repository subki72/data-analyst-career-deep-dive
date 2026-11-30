-- Migration 001: Normalized schema for Data Science & Data Analyst salary records.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS experience_levels (
    code TEXT PRIMARY KEY CHECK (code IN ('EN', 'MI', 'SE', 'EX')),
    label TEXT NOT NULL CHECK (length(trim(label)) > 0)
);

INSERT OR IGNORE INTO experience_levels (code, label) VALUES
    ('EN', 'Entry-level'),
    ('MI', 'Mid-level'),
    ('SE', 'Senior-level'),
    ('EX', 'Executive-level');

CREATE TABLE IF NOT EXISTS employment_types (
    code TEXT PRIMARY KEY CHECK (code IN ('PT', 'FT', 'CT', 'FL')),
    label TEXT NOT NULL CHECK (length(trim(label)) > 0)
);

INSERT OR IGNORE INTO employment_types (code, label) VALUES
    ('PT', 'Part-time'),
    ('FT', 'Full-time'),
    ('CT', 'Contract'),
    ('FL', 'Freelance');

CREATE TABLE IF NOT EXISTS ds_salaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    work_year INTEGER NOT NULL CHECK (work_year BETWEEN 2000 AND 2100),
    experience_level TEXT NOT NULL REFERENCES experience_levels(code)
        CHECK (experience_level IN ('EN', 'MI', 'SE', 'EX')),
    employment_type TEXT NOT NULL REFERENCES employment_types(code)
        CHECK (employment_type IN ('PT', 'FT', 'CT', 'FL')),
    job_title TEXT NOT NULL CHECK (length(trim(job_title)) > 0),
    salary INTEGER NOT NULL CHECK (salary >= 0),
    salary_currency TEXT NOT NULL CHECK (length(trim(salary_currency)) = 3),
    salary_in_usd INTEGER NOT NULL CHECK (salary_in_usd >= 0),
    employee_residence TEXT NOT NULL CHECK (length(trim(employee_residence)) = 2),
    remote_ratio INTEGER NOT NULL CHECK (remote_ratio IN (0, 50, 100)),
    company_location TEXT NOT NULL CHECK (length(trim(company_location)) = 2),
    company_size TEXT NOT NULL CHECK (company_size IN ('S', 'M', 'L'))
);

CREATE INDEX IF NOT EXISTS idx_ds_salaries_work_year
    ON ds_salaries (work_year);

CREATE INDEX IF NOT EXISTS idx_ds_salaries_experience_level
    ON ds_salaries (experience_level);

CREATE INDEX IF NOT EXISTS idx_ds_salaries_employment_type
    ON ds_salaries (employment_type);

CREATE INDEX IF NOT EXISTS idx_ds_salaries_company_location
    ON ds_salaries (company_location);

CREATE INDEX IF NOT EXISTS idx_ds_salaries_job_title
    ON ds_salaries (job_title);
