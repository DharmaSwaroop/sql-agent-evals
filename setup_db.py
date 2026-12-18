import sqlite3

conn = sqlite3.connect("school.db")
cur = conn.cursor()

# Start fresh every time you run this script
cur.executescript("""
DROP TABLE IF EXISTS enrollments;
DROP TABLE IF EXISTS students;
DROP TABLE IF EXISTS courses;

CREATE TABLE students (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    major TEXT,
    year INTEGER          -- 1 = first year ... 4 = fourth year
);

CREATE TABLE courses (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    dept TEXT,
    credits INTEGER
);

CREATE TABLE enrollments (
    student_id INTEGER REFERENCES students(id),
    course_id INTEGER REFERENCES courses(id),
    grade TEXT            -- 'A', 'B', 'C', or NULL if in progress
);
""")

cur.executemany("INSERT INTO students VALUES (?, ?, ?, ?)", [
    (1, "Asha", "CS", 4), (2, "Ben", "Math", 2), (3, "Chen", "CS", 1),
    (4, "Diego", "Physics", 3), (5, "Elif", "CS", 2), (6, "Farah", "Math", 4),
    (7, "Gopal", "CS", 3), (8, "Hana", "Biology", 1),
])

cur.executemany("INSERT INTO courses VALUES (?, ?, ?, ?)", [
    (1, "Operating Systems", "CS", 3), (2, "Machine Learning", "CS", 3),
    (3, "Linear Algebra", "Math", 4), (4, "Quantum Mechanics", "Physics", 4),
    (5, "Genetics", "Biology", 3),
])

cur.executemany("INSERT INTO enrollments VALUES (?, ?, ?)", [
    (1, 1, "A"), (1, 2, "B"), (2, 3, "A"), (3, 1, None), (3, 2, "C"),
    (4, 4, "B"), (4, 3, "A"), (5, 1, "B"), (5, 2, "A"), (6, 3, "B"),
    (7, 1, "A"), (7, 2, "A"), (7, 3, "C"), (8, 5, None), (2, 2, "B"),
])

conn.commit()
conn.close()
print("Created school.db with tables: students, courses, enrollments")
