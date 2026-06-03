import { examWorkflow } from '../workflows/exam_workflow.js';
import { getFailoverThresholds } from '../thresholds.js';

const vus = parseInt(__ENV.VUS || '200', 10);

export const options = {
    scenarios: {
        failover_smoke: {
            executor: 'ramping-vus',
            startVUs: 0,
            stages: [
                { duration: '30s', target: vus },
                { duration: '9m', target: vus },
                { duration: '30s', target: 0 },
            ],
            gracefulRampDown: '10s',
        },
    },
    thresholds: Object.assign({}, getFailoverThresholds(), {
        http_req_failed: ['rate<0.10'],
        http_req_duration: ['p(95)<5000'],
    }),
};

export default function () {
    examWorkflow();
}
