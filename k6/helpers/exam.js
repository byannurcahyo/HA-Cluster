import http from 'k6/http';
import { check } from 'k6';
import {
    BASE_URL,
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

const READ_PARAMS = { redirects: 5, timeout: '60s' };
const WRITE_PARAMS = { redirects: 5, timeout: '60s' };

export function parseQuestionState(body) {
    let testLogId = null;
    let answerIds = [];
    let nextQuestionId = '0';
    let prevQuestionId = '0';
    let testuserId = null;
    let examtime = null;
    let displayTime = null;
    let reactionTime = null;

    if (!body) return { testLogId, answerIds, nextQuestionId, prevQuestionId, testuserId, examtime, displayTime, reactionTime };

    const logMatch = body.match(/name="testlogid"[^>]*value="(\d+)"/);
    if (logMatch) testLogId = logMatch[1];

    const ansMatches = body.match(/name="answpos"[^>]*value="(\d+)"/g);
    if (ansMatches) {
        answerIds = ansMatches
            .map((m) => m.match(/value="(\d+)"/)[1])
            .filter((v) => v !== '0');
    }

    const nextMatch = body.match(/name="nextquestionid"[^>]*value="(\d+)"/);
    if (nextMatch) nextQuestionId = nextMatch[1];

    const prevMatch = body.match(/name="prevquestionid"[^>]*value="([^"]*)"/);
    if (prevMatch) prevQuestionId = prevMatch[1];

    const tuMatch = body.match(/name="testuser_id"[^>]*value="(\d+)"/);
    if (tuMatch) testuserId = tuMatch[1];

    const etMatch = body.match(/name="examtime"[^>]*value="([^"]*)"/);
    if (etMatch) examtime = etMatch[1];

    const dtMatch = body.match(/name="display_time"[^>]*value="([^"]*)"/);
    if (dtMatch) displayTime = dtMatch[1];

    const rtMatch = body.match(/name="reaction_time"[^>]*value="([^"]*)"/);
    if (rtMatch) reactionTime = rtMatch[1];

    return { testLogId, answerIds, nextQuestionId, prevQuestionId, testuserId, examtime, displayTime, reactionTime };
}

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

    let testIds = [];
    if (ok && res.body) {
        const matches = res.body.match(/tce_test(?:_start|_execute)\.php\?testid=(\d+)/g);
        if (matches) {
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

export function showTestInfo(testId) {
    const url = `${BASE_URL}/public/code/tce_test_start.php?testid=${testId}`;

    const start = Date.now();
    const res = http.get(url, READ_PARAMS);
    const elapsed = Date.now() - start;

    readLatency.add(elapsed);
    totalReads.add(1);

    const ok = check(res, {
        'test info loaded': (r) => r.status === 200,
        'test info has content': (r) => r.body && r.body.length > 0,
    });

    readSuccessRate.add(ok ? 1 : 0);
    errorRate.add(ok ? 0 : 1);
    if (!ok) failedRequests.add(1);

    const hasStartButton = ok && res.body
        ? (res.body.includes('terminatetest') || res.body.includes('testid'))
        : false;

    return { response: res, hasStartButton };
}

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

export function submitAnswer(testId, state) {
    const answerIds = state.answerIds || [];
    const pick = answerIds.length > 0
        ? answerIds[Math.floor(Math.random() * answerIds.length)]
        : null;

    const nextId = state.nextQuestionId || '0';
    const isLast = (nextId === '0' || nextId === '' || nextId === 0);

    const payload = {
        testid: testId,
        testlogid: state.testLogId,
        testuser_id: state.testuserId,
        examtime: state.examtime || '',
        display_time: state.displayTime || '',
        reaction_time: state.reactionTime || '',
        nextquestion: 'next',
        nextquestionid: nextId,
        prevquestionid: state.prevQuestionId || '0',
        autonext: '1',
        finish: isLast ? '1' : '0',
    };

    if (pick !== null) {
        payload.answpos = pick;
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

    const newState = ok ? parseQuestionState(res.body) : {};
    return { response: res, ...newState };
}

export function endExam(testId, state) {
    const payload1 = {
        testid: testId,
        testlogid: state.testLogId || '',
        testuser_id: state.testuserId || '',
        terminatetest: '1',
    };

    const start = Date.now();
    http.post(EXAM_EXECUTE_URL, payload1, WRITE_PARAMS);

    const payload2 = {
        testid: testId,
        testlogid: state.testLogId || '',
        testuser_id: state.testuserId || '',
        forceterminate: 'forceterminate',
        terminationform: '1',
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
