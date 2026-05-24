import http from 'k6/http';
import { check } from 'k6';
import {
    EXAM_LIST_URL,
    EXAM_EXECUTE_URL,
} from '../config/env.js';
import {
    readLatency,
    writeLatency,
    readSuccessRate,
    writeSuccessRate,
    totalReads,
    totalWrites,
    failedRequests,
    errorRate,
    examStartFailureRate,
    answerSubmitFailureRate,
} from './metrics.js';

// Shared request parameters — timeout prevents VU from hanging indefinitely
// when the server is overloaded or during failover events.
const READ_PARAMS = { redirects: 5, timeout: '30s' };
const WRITE_PARAMS = { redirects: 5, timeout: '30s' };

/**
 * Parse question state from a TCExam execute page response body.
 * Returns { testLogId, answerIds, nextQuestionId, prevQuestionId }
 */
function parseQuestionState(body) {
    let testLogId = null;
    let answerIds = [];
    let nextQuestionId = '0';
    let prevQuestionId = '0';

    if (!body) return { testLogId, answerIds, nextQuestionId, prevQuestionId };

    const logMatch = body.match(/name="testlogid"\s+value="(\d+)"/);
    if (logMatch) testLogId = logMatch[1];

    // Answer radio buttons: name="answpos" value="N" (skip value="0" = no answer)
    const ansMatches = body.match(/name="answpos"[^>]+value="(\d+)"/g);
    if (ansMatches) {
        answerIds = ansMatches
            .map((m) => m.match(/value="(\d+)"/)[1])
            .filter((v) => v !== '0');
    }

    const nextMatch = body.match(/name="nextquestionid"[^>]+value="(\d+)"/);
    if (nextMatch) nextQuestionId = nextMatch[1];

    const prevMatch = body.match(/name="prevquestionid"[^>]+value="(\d+)"/);
    if (prevMatch) prevQuestionId = prevMatch[1];

    return { testLogId, answerIds, nextQuestionId, prevQuestionId };
}

/**
 * Fetch the exam list page (GET index.php after login).
 * TCExam 16.x shows available tests on index.php with links like
 * tce_test_start.php?testid=N
 *
 * This is a READ operation.
 * Returns: { response, testIds[] }
 */
export function listExams() {
    const start = Date.now();
    const res = http.get(EXAM_LIST_URL, READ_PARAMS);
    const elapsed = Date.now() - start;

    readLatency.add(elapsed);
    totalReads.add(1);

    const ok = check(res, {
        'exam list loaded': (r) => r.status === 200,
        'exam list has content': (r) => r.body && r.body.length > 0,
    });

    readSuccessRate.add(ok ? 1 : 0);
    errorRate.add(ok ? 0 : 1);
    if (!ok) failedRequests.add(1);

    // Parse test IDs from the response body.
    // TCExam shows either:
    //   tce_test_start.php?testid=N   (fresh start)
    //   tce_test_execute.php?testid=N (continue an existing session)
    // Match both so the workflow functions in any DB state.
    let testIds = [];
    if (ok && res.body) {
        const matches = res.body.match(/tce_test(?:_start|_execute)\.php\?testid=(\d+)/g);
        if (matches) {
            // Deduplicate: a testid may appear multiple times (start + continue links)
            const seen = new Set();
            for (const m of matches) {
                const id = m.match(/testid=(\d+)/)[1];
                seen.add(id);
            }
            testIds = Array.from(seen);
        }
    }

    return { response: res, testIds: testIds };
}

/**
 * Start an exam by requesting tce_test_execute.php?testid=N.
 * TCExam 16.x creates the test session and shows the first question.
 *
 * This is a WRITE operation (creates test log entry in DB).
 * Returns: { response, testLogId, answerIds, nextQuestionId }
 */
export function startExam(testId) {
    const url = `${EXAM_EXECUTE_URL}?testid=${testId}`;

    const start = Date.now();
    const res = http.get(url, WRITE_PARAMS);
    const elapsed = Date.now() - start;

    writeLatency.add(elapsed);
    totalWrites.add(1);

    const ok = check(res, {
        'exam started': (r) => r.status === 200,
        'exam has question form': (r) =>
            r.body && r.body.includes('name="testlogid"'),
    });

    writeSuccessRate.add(ok ? 1 : 0);
    errorRate.add(ok ? 0 : 1);
    examStartFailureRate.add(ok ? 0 : 1);
    if (!ok) failedRequests.add(1);

    const state = ok ? parseQuestionState(res.body) : {};
    return { response: res, ...state };
}

/**
 * Fetch the current question page (GET tce_test_execute.php with testid).
 * This re-loads the current question without submitting anything.
 *
 * This is a READ operation.
 * Returns: { response, testLogId, answerIds[] }
 */
export function fetchQuestion(testId) {
    const url = `${EXAM_EXECUTE_URL}?testid=${testId}`;

    const start = Date.now();
    const res = http.get(url, READ_PARAMS);
    const elapsed = Date.now() - start;

    readLatency.add(elapsed);
    totalReads.add(1);

    const ok = check(res, {
        'question fetched': (r) => r.status === 200,
        'question has content': (r) => r.body && r.body.length > 100,
    });

    readSuccessRate.add(ok ? 1 : 0);
    errorRate.add(ok ? 0 : 1);
    if (!ok) failedRequests.add(1);

    const state = ok ? parseQuestionState(res.body) : {};
    return { response: res, ...state };
}

/**
 * Submit an answer and move to the next question.
 * POST to tce_test_execute.php with testid, testlogid, answpos, nextquestion, nextquestionid.
 *
 * This is a WRITE operation.
 */
export function submitAnswer(testId, testLogId, answerIds, nextQuestionId) {
    const payload = {
        testid: testId,
        testlogid: testLogId,
        nextquestion: 'next',
        nextquestionid: nextQuestionId || '0',
        prevquestionid: '0',
    };

    // Select one random answer from available answer IDs
    if (answerIds && answerIds.length > 0) {
        const pick =
            answerIds[Math.floor(Math.random() * answerIds.length)];
        payload['answpos'] = pick;
    }

    const start = Date.now();
    const res = http.post(EXAM_EXECUTE_URL, payload, WRITE_PARAMS);
    const elapsed = Date.now() - start;

    writeLatency.add(elapsed);
    totalWrites.add(1);

    const ok = check(res, {
        'answer submitted': (r) => r.status === 200,
        'answer accepted': (r) =>
            r.body &&
            !r.body.includes('class="error"') &&
            r.body.includes('name="testlogid"'),
    });

    writeSuccessRate.add(ok ? 1 : 0);
    errorRate.add(ok ? 0 : 1);
    answerSubmitFailureRate.add(ok ? 0 : 1);
    if (!ok) failedRequests.add(1);

    const state = ok ? parseQuestionState(res.body) : {};
    return { response: res, ...state };
}

/**
 * Terminate the current exam session.
 * Two-step process in TCExam 16.x:
 *   1. POST with terminatetest=1  (shows confirmation)
 *   2. POST with forceterminate=forceterminate (actually ends it)
 *
 * This is a WRITE operation.
 */
export function endExam(testId, testLogId) {
    // Step 1: Request termination
    const payload1 = {
        testid: testId,
        testlogid: testLogId || '',
        terminatetest: '1',
    };

    const start = Date.now();
    const res1 = http.post(EXAM_EXECUTE_URL, payload1, WRITE_PARAMS);

    // Step 2: Confirm termination
    const payload2 = {
        testid: testId,
        testlogid: testLogId || '',
        forceterminate: 'forceterminate',
    };

    const res2 = http.post(EXAM_EXECUTE_URL, payload2, WRITE_PARAMS);
    const elapsed = Date.now() - start;

    writeLatency.add(elapsed);
    totalWrites.add(1);

    const ok = check(res2, {
        'exam ended': (r) => r.status === 200,
    });

    writeSuccessRate.add(ok ? 1 : 0);
    errorRate.add(ok ? 0 : 1);
    if (!ok) failedRequests.add(1);

    return res2;
}
