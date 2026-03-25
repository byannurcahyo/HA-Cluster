import { sleep } from 'k6';
import { randomUser, login } from '../helpers/auth.js';
import {
    listExams,
    startExam,
    fetchQuestion,
    submitAnswer,
    endExam,
} from '../helpers/exam.js';
import { activeSessions } from '../helpers/metrics.js';

const ITERATIONS_PER_SESSION = 20;
const READ_RATIO = 0.7;   // 70% reads
const TEST_ID = '1';      // Default exam test ID

/**
 * Read-heavy workflow: 70% read (fetch questions) + 30% write (submit answers).
 *
 * Flow:
 *   1. Login as a random seeded student
 *   2. List available exams
 *   3. Start an exam session
 *   4. Loop N iterations:
 *      - 70% chance: fetch question (READ)
 *      - 30% chance: submit answer (WRITE)
 *   5. End exam
 *
 * Resilience:
 *   - Each step checks the previous response before proceeding.
 *   - On failure, the VU backs off briefly and bails out instead of
 *     hammering a degraded server with cascading requests.
 */
export function readHeavyWorkflow() {
    // 1. Pick a random user and login
    const user = randomUser();
    const loginRes = login(user.username, user.password);
    if (loginRes.status !== 200) {
        sleep(Math.random() * 3 + 2); // back off 2-5s before retry
        return;
    }

    sleep(Math.random() * 2 + 1); // 1-3s

    // 2. List exams
    const listResult = listExams();
    if (listResult.response.status !== 200) {
        sleep(Math.random() * 2 + 1);
        activeSessions.add(-1);
        return;
    }
    sleep(Math.random() * 2 + 1);

    // Pick a test ID from the list, or fall back to default
    const testId =
        listResult.testIds.length > 0 ? listResult.testIds[0] : TEST_ID;

    // 3. Start exam — creates test session, returns first question
    const startResult = startExam(testId);
    if (startResult.response.status !== 200) {
        sleep(Math.random() * 2 + 1);
        activeSessions.add(-1);
        return;
    }
    sleep(Math.random() * 2 + 1);

    // Track current question state across iterations
    let testLogId = startResult.testLogId;
    let answerIds = startResult.answerIds || [];
    let nextQuestionId = startResult.nextQuestionId || '0';

    // If startExam didn't give us answer IDs, fetch the question page
    if (!testLogId) {
        const q = fetchQuestion(testId);
        if (q.testLogId) testLogId = q.testLogId;
        answerIds = q.answerIds || [];
        nextQuestionId = q.nextQuestionId || '0';
    }

    // 4. Mixed read/write loop
    let consecutiveErrors = 0;
    for (let i = 0; i < ITERATIONS_PER_SESSION; i++) {
        const roll = Math.random();
        let res;

        if (roll < READ_RATIO) {
            // READ: Fetch question
            const q = fetchQuestion(testId);
            res = q.response;
            if (q.testLogId) testLogId = q.testLogId;
            if (q.answerIds && q.answerIds.length > 0) answerIds = q.answerIds;
            if (q.nextQuestionId) nextQuestionId = q.nextQuestionId;
        } else {
            // WRITE: Submit a random answer and move to next question
            if (testLogId) {
                const result = submitAnswer(testId, testLogId, answerIds, nextQuestionId);
                res = result.response;
                if (result.testLogId) testLogId = result.testLogId;
                if (result.answerIds && result.answerIds.length > 0)
                    answerIds = result.answerIds;
                if (result.nextQuestionId) nextQuestionId = result.nextQuestionId;
            } else {
                // No testLogId — fall back to a read
                const q = fetchQuestion(testId);
                res = q.response;
                if (q.testLogId) testLogId = q.testLogId;
                if (q.answerIds && q.answerIds.length > 0) answerIds = q.answerIds;
                if (q.nextQuestionId) nextQuestionId = q.nextQuestionId;
            }
        }

        // Circuit breaker: if 3 consecutive errors, stop hammering
        if (res.status !== 200) {
            consecutiveErrors++;
            if (consecutiveErrors >= 3) {
                sleep(Math.random() * 3 + 2);
                break;
            }
        } else {
            consecutiveErrors = 0;
        }

        sleep(Math.random() * 2 + 1); // 1-3s between operations
    }

    // 5. End exam
    endExam(testId, testLogId);
    activeSessions.add(-1);

    sleep(1);
}

export default readHeavyWorkflow;
