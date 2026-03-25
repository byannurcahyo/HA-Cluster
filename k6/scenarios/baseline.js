import { readHeavyWorkflow } from '../workflows/read_heavy.js';
import { globalThresholds } from '../thresholds.js';

export const options = {
    scenarios: {
        baseline: {
            executor: 'ramping-vus',
            startVUs: 0,
            stages: [
                { duration: '10m', target: 1000 },  // Ramp up
                { duration: '30m', target: 1000 },  // Sustained load
                { duration: '5m', target: 0 },      // Ramp down
            ],
            gracefulRampDown: '30s',
        },
    },
    thresholds: Object.assign({}, globalThresholds, {
        http_req_duration: ['p(95)<1000'],   // p95 < 1s
        http_req_failed: ['rate<0.005'],     // < 0.5% failure
        error_rate: ['rate<0.005'],          // < 0.5% custom error rate
    }),
};

export default function () {
    readHeavyWorkflow();
}
