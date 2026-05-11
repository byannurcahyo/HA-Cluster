import { textSummary } from 'https://jslib.k6.io/k6-utils/1.4.0/index.js';
import { readHeavyWorkflow } from '../workflows/read_heavy.js';
import { writeHeavyWorkflow } from '../workflows/write_heavy.js';
import { failoverRTO } from '../helpers/metrics.js';

let firstErrorTimestamp = null;
let firstRecoveryTimestamp = null;
let inErrorState = false;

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
    thresholds: {
        http_req_failed: ['rate<0.10'],
        http_req_duration: ['p(95)<5000'],
        error_rate: ['rate<0.10'],
        failover_rto_seconds: ['p(95)<60'],
    },
};

export default function () {
    const startTime = Date.now();

    if (Math.random() < 0.7) {
        readHeavyWorkflow();
    } else {
        writeHeavyWorkflow();
    }

    const endTime = Date.now();
    const iterationDuration = (endTime - startTime) / 1000;

    if (iterationDuration > 10) {
        if (!inErrorState) {
            inErrorState = true;
            firstErrorTimestamp = startTime;
            console.log(`[FAILOVER-SMOKE] Error state detected at ${new Date(startTime).toISOString()}`);
        }
    } else if (inErrorState && iterationDuration < 5) {
        inErrorState = false;
        firstRecoveryTimestamp = Date.now();
        const rtoSeconds = (firstRecoveryTimestamp - firstErrorTimestamp) / 1000;
        failoverRTO.add(rtoSeconds);
        console.log(`[FAILOVER-SMOKE] Recovery detected. RTO = ${rtoSeconds.toFixed(2)}s`);
    }
}

export function handleSummary(data) {
    const rtoData = data.metrics.failover_rto_seconds;
    const failoverSummary = {
        failover_smoke: {
            vus: vus,
            duration_total: '~10m',
            inject_at: '4m (auto)',
            rto_p95: rtoData && rtoData.values.count > 0 ? rtoData.values['p(95)'].toFixed(2) + 's' : 'N/A',
            rto_avg: rtoData && rtoData.values.count > 0 ? rtoData.values.avg.toFixed(2) + 's' : 'N/A',
            rto_max: rtoData && rtoData.values.count > 0 ? rtoData.values.max.toFixed(2) + 's' : 'N/A',
            first_error: firstErrorTimestamp
                ? new Date(firstErrorTimestamp).toISOString()
                : 'No errors detected',
            first_recovery: firstRecoveryTimestamp
                ? new Date(firstRecoveryTimestamp).toISOString()
                : 'No recovery detected',
        },
    };

    return {
        stdout: textSummary(data, { indent: ' ', enableColors: true }) +
            '\n\n' + '█ FAILOVER SMOKE RESULTS\n\n' +
            JSON.stringify(failoverSummary, null, 2) + '\n',
    };
}
