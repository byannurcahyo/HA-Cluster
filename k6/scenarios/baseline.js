import { readHeavyWorkflow } from '../workflows/read_heavy.js';
import { globalThresholds } from '../thresholds.js';

const vus = parseInt(__ENV.VUS || '1000', 10);
const rampUpMin = Math.min(10, Math.max(2, Math.ceil(vus / 100)));
const rampDownMin = 5;
const sustainedMin = 50 - rampUpMin - rampDownMin;

export const options = {
    scenarios: {
        baseline: {
            executor: 'ramping-vus',
            startVUs: 0,
            stages: [
                { duration: `${rampUpMin}m`, target: vus },
                { duration: `${sustainedMin}m`, target: vus },
                { duration: `${rampDownMin}m`, target: 0 },
            ],
            gracefulRampDown: '30s',
        },
    },
    thresholds: Object.assign({}, globalThresholds, {
        http_req_duration: ['p(95)<1000'],
        http_req_failed: ['rate<0.005'],
        error_rate: ['rate<0.005'],
    }),
};

export default function () {
    readHeavyWorkflow();
}
