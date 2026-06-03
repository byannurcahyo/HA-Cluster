import { examWorkflow } from '../workflows/exam_workflow.js';
import { getStressThresholds } from '../thresholds.js';

export const options = {
    scenarios: {
        stress: {
            executor: 'ramping-vus',
            startVUs: 0,
            stages: [
                { duration: '5m', target: 500 },
                { duration: '5m', target: 500 },
                { duration: '5m', target: 1000 },
                { duration: '5m', target: 1000 },
                { duration: '5m', target: 1500 },
                { duration: '5m', target: 1500 },
                { duration: '5m', target: 2000 },
                { duration: '5m', target: 2000 },
                { duration: '5m', target: 2000 },
                { duration: '5m', target: 2500 },
                { duration: '5m', target: 2500 },
                { duration: '5m', target: 0 },
            ],
            gracefulRampDown: '30s',
        },
    },
    thresholds: getStressThresholds(),
};

export default function () {
    examWorkflow();
}
