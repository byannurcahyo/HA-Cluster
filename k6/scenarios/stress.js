import { readHeavyWorkflow } from '../workflows/read_heavy.js';
import { writeHeavyWorkflow } from '../workflows/write_heavy.js';
import { getStressThresholds } from '../thresholds.js';
import { TOPOLOGY } from '../config/env.js';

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
    thresholds: getStressThresholds(TOPOLOGY),
};

const isMm = TOPOLOGY.startsWith('mm');

export default function () {
    if (isMm) {
        if (Math.random() < 0.5) {
            readHeavyWorkflow();
        } else {
            writeHeavyWorkflow();
        }
    } else {
        if (Math.random() < 0.6) {
            readHeavyWorkflow();
        } else {
            writeHeavyWorkflow();
        }
    }
}
