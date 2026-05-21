import { readHeavyWorkflow } from '../workflows/read_heavy.js';
import { writeHeavyWorkflow } from '../workflows/write_heavy.js';
import { globalThresholds } from '../thresholds.js';

const vus = parseInt(__ENV.VUS || '1000', 10);
const totalDuration = 45;
const rampUpMin = Math.min(10, Math.max(3, Math.ceil(vus / 200)));
const rampDownMin = 5;
const sustainedMin = totalDuration - rampUpMin - rampDownMin;

export const options = {
    scenarios: {
        failover_load: {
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
        http_req_duration: ['p(95)<2000'],
        http_req_failed: ['rate<0.05'],
        error_rate: ['rate<0.05'],
    }),
};

export default function () {
    if (Math.random() < 0.7) {
        readHeavyWorkflow();
    } else {
        writeHeavyWorkflow();
    }
}
