/**
 * Smoke test — quick sanity check before running full load tests.
 * 100 VUs, 3 minutes. Verifies login + exam flow works end-to-end.
 */
import { readHeavyWorkflow } from '../workflows/read_heavy.js';

export const options = {
    scenarios: {
        smoke: {
            executor: 'ramping-vus',
            startVUs: 0,
            stages: [
                { duration: '30s', target: 100 },  // Ramp up
                { duration: '2m', target: 100 },   // Sustained load (2 minutes)
                { duration: '30s', target: 0 },    // Ramp down
            ],
            gracefulRampDown: '10s',
        },
    },
    thresholds: {
        http_req_failed: ['rate<0.05'],   // < 5% failure
        http_req_duration: ['p(95)<3000'], // p95 < 3s
    },
};

export default function () {
    readHeavyWorkflow();
}
