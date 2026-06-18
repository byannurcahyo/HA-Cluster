# TCEXAM.md — TCExam Workflow & Data Model

## Overview

TCExam 16.x adalah open-source Computer-Based Test (CBT) system berbasis PHP/PostgreSQL yang digunakan sebagai workload aplikasi untuk benchmarking HA cluster. Semua interaksi user dilakukan melalui HTML form scraping — TCExam tidak menyediakan REST API.

**Request path saat load test:**

```
K6 VU → Nginx (core) → PHP-FPM → PgBouncer → HAProxy → PostgreSQL (DB node)
```

---

## Database Schema

### Seeded Tables (created by Python seeder, read-only during test)

| Table                    | Count  | Purpose                                                     |
| ------------------------ | ------ | ----------------------------------------------------------- |
| `tce_users`              | 2205   | User accounts (2200 students + 5 admins)                    |
| `tce_user_groups`        | 1      | Group definition: group_id=1 "Students"                     |
| `tce_usrgroups`          | 2200   | User-to-group membership (all students → group 1)           |
| `tce_modules`            | 5      | Course modules (containers for subjects)                    |
| `tce_subjects`           | 20     | Exam subjects (4 per module, Indonesian networking topics)  |
| `tce_questions`          | 500    | MCQ questions (25 per subject, from 59 template pool)       |
| `tce_answers`            | 2000   | Answer options (4 per question, exactly 1 correct)          |
| `tce_tests`              | 10     | Test/exam definitions                                       |
| `tce_test_subject_set`   | 30     | Question selection rules (3 per test: difficulty 2/3/4)     |
| `tce_test_subjects`      | ~90    | M:N link: which subjects feed into which subject-set        |
| `tce_testgroups`         | 10     | Group access grants (all 10 tests → group 1)                |

### Runtime Tables (written by PHP during load test)

| Table                        | Written At          | Purpose                                          |
| ---------------------------- | ------------------- | ------------------------------------------------ |
| `tce_sessions`               | Login (INSERT), Logout (DELETE) | PHP session storage               |
| `tce_tests_users`            | Start Exam (INSERT), Submit/End (UPDATE) | Per-user exam registration, status tracking |
| `tce_tests_logs`             | Start Exam (INSERT 30 rows), Submit Answer (UPDATE) | Per-question attempt records    |
| `tce_tests_logs_answers`     | Submit Answer (INSERT)        | Per-answer selection records                     |
| `tce_testuser_stat`          | End Exam            | Aggregated statistics per test-user              |

### Entity Relationships

```
tce_modules (5)
  └── tce_subjects (20, FK → module)
        └── tce_questions (500, FK → subject, has difficulty 2/3/4)
              └── tce_answers (4 per question, 1 correct)

tce_users (2205)
  └── tce_usrgroups → tce_user_groups (group_id=1 "Students")
                                           └── tce_testgroups → tce_tests (10)

tce_tests (10)
  └── tce_test_subject_set (3 per test: difficulty 2, 3, 4)
        └── tce_test_subjects (3 random subjects per subject-set)
              └── filters which subjects' questions are eligible

Runtime:
tce_tests_users (1 per user per exam attempt, created by F_createTest())
  └── tce_tests_logs (30 per exam attempt, 1 per question)
        └── tce_tests_logs_answers (1 per answer submission)
```

---

## Seeder Workflow

**Entry point:** `scripts/seeder/seed.py` — executed on core node via Ansible role `tcexam_seeder`.

**Seeder order** (strictly sequential, each depends on previous):

```
1. UserSeeder      → tce_users, tce_user_groups, tce_usrgroups
2. QuestionSeeder  → tce_modules, tce_subjects, tce_questions, tce_answers
3. TestSeeder      → tce_tests, tce_test_subject_set, tce_test_subjects, tce_testgroups
```

### 1. UserSeeder

- Creates 2200 students (`student1`–`student2200`, `user_level=1`) + 5 admins (`admin1`–`admin5`, `user_level=10`)
- Password: `password123`, hashed via PHP `password_hash()` with bcrypt cost=4 (TCExam uses PHP's `password_verify()` for authentication)
- Names/emails from Faker `id_ID` locale (Indonesian)
- Registration numbers: `REG000001`–`REG002205`
- All students assigned to group_id=1 ("Students")

### 2. QuestionSeeder

- 5 modules → 20 subjects (4 per module) → 500 questions (25 per subject) → 2000 answers (4 per question)
- Questions drawn from `NETWORKING_QUESTIONS` — a hardcoded pool of **59 Indonesian SMK-level networking MCQ templates** in `scripts/seeder/models/questions_indonesia.py`
- `random.choices()` allows repetition (500 > 59 templates)
- Each question: `question_type=1` (single-choice MCQ), `question_difficulty=random(2,3,4)`
- Each answer: 4 options, exactly 1 correct (`answer_isright=True`)

### 3. TestSeeder

- Creates **10 tests** with names "Exam 1: \<catch_phrase\>" through "Exam 10: \<catch_phrase\>"
- Test configuration:
  - Duration: **50 minutes** (`test_duration_time=50`)
  - Window: yesterday to +180 days (all tests currently active)
  - IP range: `*.*.*.*` (any IP)
  - Scoring: +1 correct, 0 wrong, 0 unanswered, max_score=100, passing_threshold=60
  - `test_random_questions_select=true`, `test_random_questions_order=true`
  - `test_random_answers_select=true`, `test_random_answers_order=true`
  - `test_repeatable=1` (students can retake)
  - `test_logout_on_timeout=true`
- **Question selection per test** via 3 subject-sets:

| Subject-Set | Difficulty | Questions | Subjects Linked |
| ----------- | ---------- | --------- | --------------- |
| Set A       | 2 (easy)   | 10        | 3 random        |
| Set B       | 3 (medium) | 10        | 3 random        |
| Set C       | 4 (hard)   | 10        | 3 random        |
| **Total**   |            | **30**    |                 |

- Each subject-set links to 3 random subjects from the pool of 20
- TCExam selects actual questions **at runtime** when user starts exam — subject-sets only define rules
- All 10 tests granted to group_id=1 → all 2200 students can access all exams
- `tce_tests_users` is **NOT pre-seeded** — TCExam creates rows dynamically via `F_createTest()` when user starts exam. Pre-seeding violates UNIQUE constraint on `(testuser_test_id, testuser_user_id, testuser_status)`.

### Seeder Execution (Ansible)

Ansible role `tcexam_seeder` (`ansible/roles/tcexam_seeder/tasks/main.yml`):

1. Install Python3 + pip on core node
2. rsync `scripts/seeder/` to core node
3. Create Python virtualenv, install requirements
4. Create `tcexam` database and user if not exists
5. Run migration: `postgresql_db_structure.sql` (creates all `tce_*` tables) + `db_data.sql` (TCExam defaults)
6. Create performance indexes: `idx_tce_sessions_id_expiry`, `idx_tce_tests_logs_answers_testlog`
7. Run `VACUUM ANALYZE`
8. (mm-* only) Drop pglogical subscriptions to isolate node1 for seeding
9. **Run Python seeder** (`seed.py`)
10. (mm-* only) Rebuild pglogical replication: truncate node2/node3, create subscriptions, backfill, verify

---

## K6 Load Test Execution Flow

### HTTP Request Sequence (Single VU Iteration)

```
1. LOGIN
   POST /public/code/index.php  {xuser_name, xuser_password, logaction=login}
   → 302 redirect → manual follow with backoff sleep
   → 200 + session cookie

2. LIST EXAMS
   GET /public/code/index.php  (authenticated homepage)
   → TCExam queries available tests for user's group
   → HTML with links: tce_test_start.php?testid=N
   → K6 parses testid from regex

3. SHOW TEST INFO
   GET /public/code/tce_test_start.php?testid=N
   → TCExam shows test details (duration, question count, etc.)

4. START EXAM  ← Heavy write operation
   GET /public/code/tce_test_execute.php?testid=N
   → TCExam calls F_createTest():
     - INSERT tce_tests_users (testuser_status=1, in progress)
     - INSERT 30 rows tce_tests_logs (1 per question, score=0)
   → Returns HTML form with first question (hidden fields: testlogid, answpos, etc.)

5. SUBMIT ANSWER × 30 questions
   POST /public/code/tce_test_execute.php
     {testid, testlogid, testuser_id, answpos, examtime, display_time,
      reaction_time, nextquestion=next, nextquestionid, prevquestionid,
      autonext=1, finish=0|1}
   → TCExam processes:
     - INSERT tce_tests_logs_answers (selected answer)
     - UPDATE tce_tests_logs (score, timestamps)
   → Returns HTML form with next question
   → K6 sleeps with calculated think time between questions

6. END EXAM (two-step termination required by TCExam)
   POST /tce_test_execute.php  {testid, testlogid, testuser_id, terminatetest=1}
   → Confirmation page
   POST /tce_test_execute.php  {testid, testlogid, testuser_id, forceterminate, terminationform=1}
   → TCExam:
     - UPDATE tce_tests_users SET status=0 (completed)
     - Finalize all log rows

7. LOGOUT
   GET /public/code/tce_logout.php
   → Session destroyed
```

### Think Time

Think time is fixed at 1.5–4.0 seconds per question for maximum throughput during benchmarking:

```
thinkTime() = 1.5 + random() × 2.5  (seconds)
```

This produces high write TPS (~100+ with 250 VUs) sufficient to stress the PostgreSQL cluster and reveal topology-level differences in replication lag and failover behavior.

### Test Selection Logic

K6 discovers tests dynamically from the exam list page. Current code picks the first test:

```javascript
const testId = listResult.testIds.length > 0 ? listResult.testIds[0] : TEST_ID;
```

All 10 tests are visible to all students (granted via group 1), so `testIds[0]` = test_id=1 ("Exam 1").

### Workflow Behavior

- **Continuous looping** — each VU takes multiple exams in sequence: login → start exam → answer 30 questions → end exam → logout → brief pause → repeat. VUs loop for the entire K6 test duration.
- **Re-enrollment** — TCExam `test_repeatable=1` allows users to retake exams. Before each test run, `make test` calls `clean-testdata` which truncates runtime tables to reset exam state.
- **Error recovery** — if startExam fails (e.g., TCExam still processing previous exam), VU logs out, waits briefly, and retries from login. No VU gets stuck in a broken state.
- **Before each test run**: `make test` calls `clean-testdata` which truncates `tce_tests_logs_answers`, `tce_tests_logs`, `tce_sessions`, `tce_tests_users`, `tce_testuser_stat` on all DB nodes. Fails loudly if DB IPs or password cannot be resolved.
- **Sequential navigation**: K6 submits answers in order (nextquestion=next), no random jumping
- **Answer selection**: random from available answer options per question

### Expected Throughput

| VUs  | Questions/Exam | Think Time | Writes/VU/iter | Est. Write TPS |
| ---- | -------------- | ---------- | --------------- | -------------- |
| 100  | 30             | 2.75s avg  | ~32             | ~30-40         |
| 250  | 30             | 2.75s avg  | ~32             | ~80-100        |
| 500  | 30             | 2.75s avg  | ~32             | ~150-200       |
| 1000 | 30             | 2.75s avg  | ~32             | ~300-400       |

---

## Test Data Cleanup

### `make clean-testdata` (runs automatically before `make test`)

Truncates on **all DB nodes** with verification:
```sql
TRUNCATE TABLE tce_tests_logs_answers CASCADE;
TRUNCATE TABLE tce_tests_logs CASCADE;
TRUNCATE TABLE tce_sessions CASCADE;
TRUNCATE TABLE tce_tests_users CASCADE;
TRUNCATE TABLE tce_testuser_stat CASCADE;
```
- **Fails loudly** if DB IPs or password cannot be resolved (no silent failure)
- Verifies row counts after truncate per node
- Does NOT reset identity sequences. Users can retake exams after this.

### `make clean-alldata` (dangerous, requires `make reset` after)

Same as above but with `RESTART IDENTITY` — resets auto-increment sequences. Wipes all runtime data. Requires full re-seed.

---

## Admin Access

### Viewing Results

```
http://core.byannurcahyo.my.id/admin/code/tce_show_result_allusers.php?testid=<N>
```

Admin credentials: `admin1`–`admin5` / `password123` (user_level=10)

This page queries `tce_tests_users` JOIN `tce_users` for per-user scores, and `tce_tests_logs` JOIN `tce_tests_logs_answers` for detailed answer breakdowns.

### TCExam Admin Panel

```
http://core.byannurcahyo.my.id/admin/code/
```

Full admin interface for managing tests, users, questions, and viewing reports.

---

## Key Configuration Values

| Setting                    | Value                                     | Source                            |
| -------------------------- | ----------------------------------------- | --------------------------------- |
| Exam duration              | 50 minutes                                | `scripts/seeder/models/tests.py`  |
| Questions per test         | 30 (10 easy + 10 medium + 10 hard)        | `scripts/seeder/seeders/test_seeder.py` |
| Answers per question       | 4 (1 correct)                             | QuestionSeeder                    |
| Total users                | 2205 (2200 students + 5 admins)           | UserSeeder                        |
| Total tests                | 10                                        | TestSeeder                        |
| Total questions in pool    | 500 (from 59 unique templates)            | QuestionSeeder                    |
| Total subjects             | 20 (4 per module × 5 modules)             | QuestionSeeder                    |
| K6 user pool               | 2200 students                             | `k6/helpers/auth.js`              |
| Default K6 VUs             | 1000                                      | `k6/scenarios/baseline.js`        |
| Default K6 duration        | 60 minutes                                | `k6/scenarios/baseline.js`        |
| TCExam test repeatable     | Yes (test_repeatable=1)                   | TestSeeder                        |
| Password (all users)       | `password123` (bcrypt, cost=4)            | UserSeeder                        |

---

## Extending: Assigning Tests to Different Modules

Currently all 10 tests draw questions from random subjects across all modules. To target specific modules:

1. **Modify TestSeeder** — change `subjects_per_test` parameter or filter subjects by `module_id` before linking to subject-sets
2. **TCExam Admin UI** — manually edit test subject-sets at `/admin/code/tce_edit_test.php`
3. **K6 test selection** — change `testIds[0]` to pick a different test_id, or add env var `TEST_ID` to K6 configuration

The question pool structure supports this naturally:
- Each subject belongs to one module
- Each subject-set links to specific subjects
- Changing which subjects are linked changes which module's questions appear in the exam
