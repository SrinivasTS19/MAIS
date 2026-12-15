PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    university_id TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    user_role TEXT NOT NULL CHECK (user_role IN ('STUDENT', 'LECTURER', 'ADMINISTRATIVE_STAFF', 'FACULTY_MEMBER')),
    account_status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (account_status IN ('ACTIVE', 'INACTIVE', 'SUSPENDED')),
    must_change_password INTEGER NOT NULL DEFAULT 1 CHECK (must_change_password IN (0, 1)),
    faculty TEXT NOT NULL DEFAULT 'Informatics'
        CHECK (faculty IN ('Informatics', 'Mechanics', 'Economics', 'Electrical', 'Administration')),
    enrollment_year INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
    UNIQUE (user_id, faculty),
    CHECK ((user_role = 'ADMINISTRATIVE_STAFF' AND faculty = 'Administration')
        OR (user_role <> 'ADMINISTRATIVE_STAFF' AND faculty IN ('Informatics', 'Mechanics', 'Economics', 'Electrical')))
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_users_email_lower ON users (lower(email));

CREATE TABLE IF NOT EXISTS password_policy_migrations (
    migration_key TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now'))
);

CREATE TABLE IF NOT EXISTS lecturer_attendance (
    attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
    lecturer_id INTEGER NOT NULL,
    faculty TEXT NOT NULL,
    work_date DATE NOT NULL,
    attendance_status TEXT NOT NULL CHECK (attendance_status IN ('PRESENT', 'ABSENT', 'LEAVE')),
    notes TEXT NOT NULL DEFAULT '',
    recorded_by INTEGER REFERENCES users (user_id) ON DELETE SET NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
    UNIQUE (lecturer_id, work_date),
    FOREIGN KEY (lecturer_id, faculty) REFERENCES users (user_id, faculty) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_lecturer_attendance_date ON lecturer_attendance (faculty, work_date);

CREATE TABLE IF NOT EXISTS courses (
    course_code TEXT PRIMARY KEY,
    course_name TEXT NOT NULL,
    faculty TEXT NOT NULL CHECK (faculty IN ('Informatics', 'Mechanics', 'Economics', 'Electrical')),
    semester INTEGER NOT NULL CHECK (semester BETWEEN 1 AND 4),
    lecturer TEXT NOT NULL,
    lecturer_id INTEGER,
    credits INTEGER NOT NULL DEFAULT 6 CHECK (credits > 0),
    UNIQUE (course_code, faculty),
    FOREIGN KEY (lecturer_id, faculty) REFERENCES users (user_id, faculty)
);

CREATE TABLE IF NOT EXISTS course_enrollments (
    enrollment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    course_code TEXT NOT NULL,
    faculty TEXT NOT NULL,
    academic_term TEXT NOT NULL,
    enrollment_status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (enrollment_status IN ('ACTIVE', 'DROPPED')),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
    UNIQUE (student_id, course_code, academic_term),
    FOREIGN KEY (student_id, faculty) REFERENCES users (user_id, faculty) ON DELETE CASCADE,
    FOREIGN KEY (course_code, faculty) REFERENCES courses (course_code, faculty)
);
CREATE INDEX IF NOT EXISTS idx_course_enrollments_course
    ON course_enrollments (course_code, academic_term, enrollment_status);

CREATE TABLE IF NOT EXISTS attendance_records (
    attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    faculty TEXT NOT NULL,
    course_code TEXT NOT NULL,
    classes_attended INTEGER NOT NULL CHECK (classes_attended >= 0),
    classes_total INTEGER NOT NULL CHECK (classes_total > 0 AND classes_attended <= classes_total),
    academic_term TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
    UNIQUE (student_id, course_code, academic_term),
    FOREIGN KEY (student_id, faculty) REFERENCES users (user_id, faculty) ON DELETE CASCADE,
    FOREIGN KEY (course_code, faculty) REFERENCES courses (course_code, faculty)
);
CREATE INDEX IF NOT EXISTS idx_attendance_student_term ON attendance_records (student_id, academic_term);

CREATE TABLE IF NOT EXISTS course_class_attendance (
    attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    lecturer_id INTEGER NOT NULL,
    course_code TEXT NOT NULL,
    faculty TEXT NOT NULL,
    attendance_date DATE NOT NULL,
    attendance_status TEXT NOT NULL CHECK (attendance_status IN ('PRESENT', 'ABSENT')),
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
    UNIQUE (student_id, course_code, attendance_date),
    FOREIGN KEY (student_id, faculty) REFERENCES users (user_id, faculty) ON DELETE CASCADE,
    FOREIGN KEY (lecturer_id, faculty) REFERENCES users (user_id, faculty),
    FOREIGN KEY (course_code, faculty) REFERENCES courses (course_code, faculty)
);
CREATE INDEX IF NOT EXISTS idx_course_class_attendance_student
    ON course_class_attendance (student_id, attendance_date DESC);

CREATE TABLE IF NOT EXISTS course_internal_marks (
    mark_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    lecturer_id INTEGER NOT NULL,
    course_code TEXT NOT NULL,
    faculty TEXT NOT NULL,
    assessment_name TEXT NOT NULL,
    score NUMERIC NOT NULL CHECK (score >= 0),
    max_score NUMERIC NOT NULL CHECK (max_score > 0 AND score <= max_score),
    credit_score NUMERIC CHECK (credit_score BETWEEN 0 AND 30),
    academic_term TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
    UNIQUE (student_id, course_code, assessment_name, academic_term),
    FOREIGN KEY (student_id, faculty) REFERENCES users (user_id, faculty) ON DELETE CASCADE,
    FOREIGN KEY (lecturer_id, faculty) REFERENCES users (user_id, faculty),
    FOREIGN KEY (course_code, faculty) REFERENCES courses (course_code, faculty)
);
CREATE INDEX IF NOT EXISTS idx_course_internal_marks_student
    ON course_internal_marks (student_id, academic_term);

CREATE TABLE IF NOT EXISTS course_assignments (
    assignment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    lecturer_id INTEGER NOT NULL,
    course_code TEXT NOT NULL,
    faculty TEXT NOT NULL,
    title TEXT NOT NULL,
    instructions TEXT NOT NULL DEFAULT '',
    due_date DATE NOT NULL,
    max_points NUMERIC NOT NULL CHECK (max_points > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
    FOREIGN KEY (lecturer_id, faculty) REFERENCES users (user_id, faculty),
    FOREIGN KEY (course_code, faculty) REFERENCES courses (course_code, faculty)
);
CREATE INDEX IF NOT EXISTS idx_course_assignments_course_due ON course_assignments (course_code, due_date);

CREATE TABLE IF NOT EXISTS course_announcements (
    announcement_id INTEGER PRIMARY KEY AUTOINCREMENT,
    lecturer_id INTEGER NOT NULL,
    course_code TEXT NOT NULL,
    faculty TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    posted_at TIMESTAMPTZ NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
    FOREIGN KEY (lecturer_id, faculty) REFERENCES users (user_id, faculty),
    FOREIGN KEY (course_code, faculty) REFERENCES courses (course_code, faculty)
);
CREATE INDEX IF NOT EXISTS idx_course_announcements_course_date
    ON course_announcements (course_code, posted_at DESC);

CREATE TABLE IF NOT EXISTS lecturer_account_setup (
    setup_key TEXT PRIMARY KEY CHECK (setup_key = 'course-lecturers'),
    completed_at TIMESTAMPTZ NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now'))
);

CREATE TABLE IF NOT EXISTS timetable_classes (
    class_id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_code TEXT NOT NULL,
    faculty TEXT NOT NULL,
    day_index INTEGER NOT NULL CHECK (day_index BETWEEN 0 AND 4),
    slot_index INTEGER NOT NULL CHECK (slot_index BETWEEN 0 AND 4),
    class_type TEXT NOT NULL CHECK (class_type IN ('Lecture', 'Seminar', 'Lab')),
    room TEXT NOT NULL,
    created_by INTEGER REFERENCES users (user_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
    UNIQUE (faculty, day_index, slot_index),
    FOREIGN KEY (course_code, faculty) REFERENCES courses (course_code, faculty)
);
CREATE INDEX IF NOT EXISTS idx_timetable_faculty_day ON timetable_classes (faculty, day_index, slot_index);
CREATE UNIQUE INDEX IF NOT EXISTS ux_timetable_id_faculty ON timetable_classes (class_id, faculty);

CREATE TABLE IF NOT EXISTS lecturer_class_attendance (
    attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
    timetable_class_id INTEGER NOT NULL,
    lecturer_id INTEGER NOT NULL,
    faculty TEXT NOT NULL,
    class_date DATE NOT NULL,
    attendance_status TEXT NOT NULL CHECK (attendance_status IN ('PRESENT', 'ABSENT', 'CANCELLED')),
    recorded_by INTEGER REFERENCES users (user_id) ON DELETE SET NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
    UNIQUE (timetable_class_id, class_date),
    FOREIGN KEY (timetable_class_id, faculty) REFERENCES timetable_classes (class_id, faculty) ON DELETE CASCADE,
    FOREIGN KEY (lecturer_id, faculty) REFERENCES users (user_id, faculty) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_lecturer_class_attendance_date
    ON lecturer_class_attendance (faculty, class_date);

CREATE TABLE IF NOT EXISTS exams (
    exam_id INTEGER PRIMARY KEY AUTOINCREMENT,
    exam_code TEXT NOT NULL UNIQUE,
    exam_name TEXT NOT NULL,
    course_code TEXT NOT NULL,
    exam_date_time TIMESTAMPTZ NOT NULL,
    registration_deadline TIMESTAMPTZ NOT NULL,
    cancellation_deadline TIMESTAMPTZ NOT NULL,
    room TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    exam_status TEXT NOT NULL DEFAULT 'SCHEDULED' CHECK (exam_status IN ('SCHEDULED', 'CANCELLED', 'COMPLETED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
    CHECK (registration_deadline <= exam_date_time),
    CHECK (cancellation_deadline <= exam_date_time)
);
CREATE INDEX IF NOT EXISTS idx_exams_datetime ON exams (exam_date_time);

CREATE TABLE IF NOT EXISTS registrations (
    registration_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES users (user_id),
    exam_id INTEGER NOT NULL REFERENCES exams (exam_id),
    registration_time TIMESTAMPTZ NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
    registration_status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (registration_status IN ('ACTIVE', 'CANCELLED')),
    UNIQUE (student_id, exam_id)
);
CREATE INDEX IF NOT EXISTS idx_registrations_exam_status ON registrations (exam_id, registration_status);
CREATE INDEX IF NOT EXISTS idx_registrations_student ON registrations (student_id);

CREATE TRIGGER IF NOT EXISTS trg_registrations_student_only_insert
BEFORE INSERT ON registrations
WHEN NOT EXISTS (SELECT 1 FROM users WHERE user_id = NEW.student_id AND user_role = 'STUDENT')
BEGIN
    SELECT RAISE(ABORT, 'Only student accounts can hold exam registrations.');
END;

CREATE TRIGGER IF NOT EXISTS trg_registrations_student_only_update
BEFORE UPDATE OF student_id ON registrations
WHEN NOT EXISTS (SELECT 1 FROM users WHERE user_id = NEW.student_id AND user_role = 'STUDENT')
BEGIN
    SELECT RAISE(ABORT, 'Only student accounts can hold exam registrations.');
END;

CREATE VIEW IF NOT EXISTS exam_availability AS
SELECT e.exam_id, e.exam_code, e.exam_name, e.course_code, e.exam_date_time,
       e.registration_deadline, e.cancellation_deadline, e.room, e.capacity, e.exam_status,
       COUNT(CASE WHEN r.registration_status = 'ACTIVE' THEN r.registration_id END) AS registered_count,
       e.capacity - COUNT(CASE WHEN r.registration_status = 'ACTIVE' THEN r.registration_id END) AS places_remaining
  FROM exams e
  LEFT JOIN registrations r ON r.exam_id = e.exam_id
 GROUP BY e.exam_id;
