import { examWorkflow } from '../workflows/exam_workflow.js';
import { smokeThresholds } from '../thresholds.js';

export const options = {
    scenarios: {
        smoke: {
            executor: 'ramping-vus',
            startVUs: 0,
            stages: [
                { duration: '30s', target: 50 },
                { duration: '2m', target: 50 },
                { duration: '30s', target: 0 },
            ],
            gracefulRampDown: '10s',
        },
    },
    thresholds: smokeThresholds,
};

export default function () {
    examWorkflow();
}
