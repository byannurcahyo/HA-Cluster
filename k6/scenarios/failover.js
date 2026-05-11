import { textSummary } from 'https://jslib.k6.io/k6-utils/1.4.0/index.js';
import { readHeavyWorkflow } from '../workflows/read_heavy.js';
import { writeHeavyWorkflow } from '../workflows/write_heavy.js';
import { failoverRTO, errorRate } from '../helpers/metrics.js';
import { globalThresholds } from '../thresholds.js';

let firstErrorTimestamp = null;
let firstRecoveryTimestamp = null;
let inErrorState = false;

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
        failover_rto_seconds: ['p(95)<30'],
    }),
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
            console.log(`[FAILOVER] Error state detected at ${new Date(startTime).toISOString()}`);
        }
    } else if (inErrorState && iterationDuration < 5) {
        inErrorState = false;
        firstRecoveryTimestamp = Date.now();
        const rtoSeconds = (firstRecoveryTimestamp - firstErrorTimestamp) / 1000;
        failoverRTO.add(rtoSeconds);
        console.log(`[FAILOVER] Recovery detected. RTO = ${rtoSeconds.toFixed(2)}s`);
    }
}

export function handleSummary(data) {
    const rtoData = data.metrics.failover_rto_seconds;
    const failoverSummary = {
        failover: {
            vus: vus,
            duration_total_min: totalDuration,
            ramp_up_min: rampUpMin,
            sustained_min: sustainedMin,
            ramp_down_min: rampDownMin,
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
            '\n\n' + '█ FAILOVER RESULTS\n\n' +
            JSON.stringify(failoverSummary, null, 2) + '\n',
    };
}
