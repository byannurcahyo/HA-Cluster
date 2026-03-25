import { readHeavyWorkflow } from '../workflows/read_heavy.js';
import { writeHeavyWorkflow } from '../workflows/write_heavy.js';
import { globalThresholds } from '../thresholds.js';

export const options = {
    scenarios: {
        stress: {
            executor: 'ramping-vus',
            startVUs: 0,
            stages: [
                { duration: '5m', target: 500 },
                { duration: '10m', target: 500 },
                { duration: '5m', target: 1000 },
                { duration: '10m', target: 1000 },
                { duration: '5m', target: 1500 },
                { duration: '10m', target: 1500 },
                { duration: '5m', target: 2000 },
                { duration: '10m', target: 2000 },
                { duration: '5m', target: 0 },
            ],
            gracefulRampDown: '30s',
        },
    },
    thresholds: Object.assign({}, globalThresholds, {
        // Abort-on-fail thresholds: stop test if system is degraded beyond recovery
        http_req_duration: [
            { threshold: 'p(95)<5000', abortOnFail: true, delayAbortEval: '30s' },
            'p(95)<1000',  // Target threshold (non-aborting)
        ],
        http_req_failed: [
            { threshold: 'rate<0.05', abortOnFail: true, delayAbortEval: '30s' },
            'rate<0.005',  // Target threshold (non-aborting)
        ],
        error_rate: [
            { threshold: 'rate<0.05', abortOnFail: true, delayAbortEval: '30s' },
            'rate<0.005',
        ],
    }),
};

/**
 * Stress test: progressive ramp from 500 to 2000 VUs.
 *
 * The test auto-aborts if:
 *   - error_rate exceeds 5% for more than 30 seconds
 *   - p95 latency exceeds 5000ms for more than 30 seconds
 *
 * Mixed workload: 60% read-heavy, 40% write-heavy.
 */
export default function () {
    if (Math.random() < 0.6) {
        readHeavyWorkflow();
    } else {
        writeHeavyWorkflow();
    }
}
