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

export function writeHeavyWorkflow() {
    let sessionActive = false;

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

    userOwnerNode.add(user.ownerNode);

    sleep(Math.random() + 0.5);

    const listResult = listExams();
    if (listResult.response.status !== 200) {
        activeSessions.add(-1);
        return;
    }
    sleep(Math.random() + 0.5);

    const testId =
        listResult.testIds.length > 0 ? listResult.testIds[0] : TEST_ID;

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

    let state = {
        testLogId: startResult.testLogId,
        answerIds: startResult.answerIds || [],
        nextQuestionId: startResult.nextQuestionId || '0',
        prevQuestionId: startResult.prevQuestionId || '0',
        testuserId: startResult.testuserId,
        examtime: startResult.examtime,
        displayTime: startResult.displayTime,
        reactionTime: startResult.reactionTime,
    };

    let consecutiveErrors = 0;
    for (let i = 0; i < ITERATIONS_PER_SESSION; i++) {
        const roll = Math.random();
        let res;

        if (roll < READ_RATIO) {
            const q = fetchQuestion(testId);
            res = q.response;
            if (q.testLogId) {
                state = {
                    testLogId: q.testLogId,
                    answerIds: q.answerIds || state.answerIds,
                    nextQuestionId: q.nextQuestionId || state.nextQuestionId,
                    prevQuestionId: q.prevQuestionId || state.prevQuestionId,
                    testuserId: q.testuserId || state.testuserId,
                    examtime: q.examtime || state.examtime,
                    displayTime: q.displayTime || state.displayTime,
                    reactionTime: q.reactionTime || state.reactionTime,
                };
            }
        } else {
            if (state.testLogId) {
                const result = submitAnswer(testId, state);
                res = result.response;
                if (result.testLogId) {
                    state = {
                        testLogId: result.testLogId,
                        answerIds: result.answerIds || state.answerIds,
                        nextQuestionId: result.nextQuestionId || state.nextQuestionId,
                        prevQuestionId: result.prevQuestionId || state.prevQuestionId,
                        testuserId: result.testuserId || state.testuserId,
                        examtime: result.examtime || state.examtime,
                        displayTime: result.displayTime || state.displayTime,
                        reactionTime: result.reactionTime || state.reactionTime,
                    };
                }
            } else {
                const q = fetchQuestion(testId);
                res = q.response;
                if (q.testLogId) {
                    state = {
                        testLogId: q.testLogId,
                        answerIds: q.answerIds || state.answerIds,
                        nextQuestionId: q.nextQuestionId || state.nextQuestionId,
                        prevQuestionId: q.prevQuestionId || state.prevQuestionId,
                        testuserId: q.testuserId || state.testuserId,
                        examtime: q.examtime || state.examtime,
                        displayTime: q.displayTime || state.displayTime,
                        reactionTime: q.reactionTime || state.reactionTime,
                    };
                }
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

    if (sessionActive) {
        endExam(testId, state);
        activeSessions.add(-1);
    }

    sleep(0.5);
}

export default writeHeavyWorkflow;
