import { sleep } from 'k6';
import { userForVu, login } from '../helpers/auth.js';
import {
    listExams,
    startExam,
    fetchQuestion,
    submitAnswer,
    endExam,
} from '../helpers/exam.js';
import { activeSessions, userOwnerNode } from '../helpers/metrics.js';

const ITERATIONS_PER_SESSION = 20;
const READ_RATIO = 0.6;
const WRITE_RATIO = 0.4;
const TEST_ID = '1';
const START_EXAM_RETRIES = 5;

/**
 * Write-heavy workflow: 60% read + 40% write (aggressive answer submission).
 *
 * Flow:
 *   1. Login as a deterministic student (one account per VU)
 *   2. List available exams
 *   3. Start an exam session (with retry)
 *   4. Loop N iterations with aggressive write pace:
 *      - 60% chance: fetch question (READ)
 *      - 40% chance: submit answer (WRITE)
 *   5. End exam
 */
export function writeHeavyWorkflow() {
    let sessionActive = false;

    // 1. Login with retry and exponential backoff
    const user = userForVu();
    let loginRes;
    for (let attempt = 0; attempt < 3; attempt++) {
        loginRes = login(user.username, user.password);
        if (loginRes.status === 200) break;
        sleep((2 ** attempt) * 0.5);
    }
    if (!loginRes || loginRes.status !== 200) {
        sleep(Math.random() * 3 + 2);
        return;
    }

    sessionActive = true;
    activeSessions.add(1);

    // Record user-to-node affinity for observability
    userOwnerNode.add(user.ownerNode);

    sleep(Math.random() + 0.5);

    // 2. List exams
    const listResult = listExams();
    if (listResult.response.status !== 200) {
        activeSessions.add(-1);
        return;
    }
    sleep(Math.random() + 0.5);

    // Pick a test ID from the list, or fall back to default
    const testId =
        listResult.testIds.length > 0 ? listResult.testIds[0] : TEST_ID;

    // 3. Start exam with retry (handles replication lag)
    let startResult = null;
    for (let attempt = 0; attempt <= START_EXAM_RETRIES; attempt++) {
        startResult = startExam(testId);
        if (startResult.testLogId) break;
        if (attempt < START_EXAM_RETRIES) {
            sleep(Math.random() * 2 + 1);
        }
    }

    if (!startResult || !startResult.testLogId) {
        activeSessions.add(-1);
        return;
    }
    sleep(Math.random() + 0.5);

    // Track current question state across iterations
    let testLogId = startResult.testLogId;
    let answerIds = startResult.answerIds || [];
    let nextQuestionId = startResult.nextQuestionId || '0';

    // 4. Mixed read/write loop — aggressive write pace
    let consecutiveErrors = 0;
    for (let i = 0; i < ITERATIONS_PER_SESSION; i++) {
        const roll = Math.random();
        let res;

        if (roll < READ_RATIO) {
            const q = fetchQuestion(testId);
            res = q.response;
            if (q.testLogId) testLogId = q.testLogId;
            if (q.answerIds && q.answerIds.length > 0) answerIds = q.answerIds;
            if (q.nextQuestionId) nextQuestionId = q.nextQuestionId;
        } else {
            if (testLogId) {
                const result = submitAnswer(testId, testLogId, answerIds, nextQuestionId);
                res = result.response;
                if (result.testLogId) testLogId = result.testLogId;
                if (result.answerIds && result.answerIds.length > 0)
                    answerIds = result.answerIds;
                if (result.nextQuestionId) nextQuestionId = result.nextQuestionId;
            } else {
                const q = fetchQuestion(testId);
                res = q.response;
                if (q.testLogId) testLogId = q.testLogId;
                if (q.answerIds && q.answerIds.length > 0) answerIds = q.answerIds;
                if (q.nextQuestionId) nextQuestionId = q.nextQuestionId;
            }
        }

        if (res.status !== 200) {
            consecutiveErrors++;
            if (consecutiveErrors >= 3) {
                sleep(Math.random() * 3 + 2);
                break;
            }
        } else {
            consecutiveErrors = 0;
        }

        sleep(Math.random() * 1.5 + 0.5);
    }

    // 5. End exam (only if we have a valid session)
    if (sessionActive) {
        endExam(testId, testLogId);
        activeSessions.add(-1);
    }

    sleep(0.5);
}

export default writeHeavyWorkflow;
