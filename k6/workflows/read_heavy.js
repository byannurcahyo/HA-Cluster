import { sleep } from 'k6';
import { userForVu, login } from '../helpers/auth.js';
import {
    listExams,
    startExam,
    submitAnswer,
    endExam,
} from '../helpers/exam.js';
import { activeSessions, userOwnerNode } from '../helpers/metrics.js';

const TEST_ID = '1';
const START_EXAM_RETRIES = 5;
const MIN_THINK_TIME = 15;
const MAX_THINK_TIME = 75;
const MAX_QUESTION_ERRORS = 5;

function randomThinkTime() {
    return Math.random() * (MAX_THINK_TIME - MIN_THINK_TIME) + MIN_THINK_TIME;
}

export function readHeavyWorkflow() {
    let sessionActive = false;

    const user = userForVu();
    let loginRes;
    for (let attempt = 0; attempt < 3; attempt++) {
        loginRes = login(user.username, user.password);
        if (loginRes.status === 200) break;
        sleep((2 ** attempt) * 0.5);
    }
    if (!loginRes || loginRes.status !== 200) {
        sleep(Math.random() * 2 + 1);
        return;
    }

    sessionActive = true;
    activeSessions.add(1);

    userOwnerNode.add(user.ownerNode);

    sleep(Math.random() * 2 + 1);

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

    while (state.testLogId) {
        if (state.answerIds && state.answerIds.length > 0) {
            const result = submitAnswer(testId, state);

            if (result.response.status === 200 && result.testLogId) {
                state = {
                    testLogId: result.testLogId,
                    answerIds: result.answerIds || [],
                    nextQuestionId: result.nextQuestionId || '0',
                    prevQuestionId: result.prevQuestionId || state.prevQuestionId,
                    testuserId: result.testuserId || state.testuserId,
                    examtime: result.examtime || state.examtime,
                    displayTime: result.displayTime || state.displayTime,
                    reactionTime: result.reactionTime || state.reactionTime,
                };
                consecutiveErrors = 0;
            } else {
                consecutiveErrors++;
                if (consecutiveErrors >= MAX_QUESTION_ERRORS) {
                    break;
                }
            }
        } else {
            state.testLogId = null;
            break;
        }

        sleep(randomThinkTime());
    }

    if (sessionActive) {
        endExam(testId, state);
        activeSessions.add(-1);
    }

    sleep(1);
}

export default readHeavyWorkflow;
