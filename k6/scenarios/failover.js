import { readHeavyWorkflow } from '../workflows/read_heavy.js';
import { writeHeavyWorkflow } from '../workflows/write_heavy.js';
import { failoverRTO, errorRate } from '../helpers/metrics.js';
import { globalThresholds } from '../thresholds.js';

// Track failover timing at the module level
let firstErrorTimestamp = null;
let firstRecoveryTimestamp = null;
let inErrorState = false;

export const options = {
    scenarios: {
        failover_load: {
            executor: 'ramping-vus',
            startVUs: 0,
            stages: [
                { duration: '5m', target: 1000 },   // Ramp up
                { duration: '35m', target: 1000 },   // Sustained — inject failure at ~t=20m
                { duration: '5m', target: 0 },       // Ramp down
            ],
            gracefulRampDown: '30s',
        },
    },
    thresholds: Object.assign({}, globalThresholds, {
        http_req_duration: ['p(95)<2000'],       // Relaxed during failover
        http_req_failed: ['rate<0.05'],          // Allow up to 5% during failover
        error_rate: ['rate<0.05'],
        failover_rto_seconds: ['p(95)<30'],      // RTO must be under 30 seconds
    }),
};

/**
 * Failover scenario: sustained load with failure injection at ~t=20min.
 *
 * Instructions:
 *   1. Start this test: k6 run scenarios/failover.js
 *   2. At approximately t=20 minutes, inject a failure:
 *      - Kill primary DB node, or
 *      - docker stop <primary-container>, or
 *      - Network partition via iptables
 *   3. The test will detect errors and track recovery timing.
 *   4. The failover_rto_seconds metric shows the recovery time.
 */
export default function () {
    const startTime = Date.now();

    // Alternate between read-heavy and write-heavy to stress both paths
    if (Math.random() < 0.7) {
        readHeavyWorkflow();
    } else {
        writeHeavyWorkflow();
    }

    const endTime = Date.now();
    const iterationDuration = (endTime - startTime) / 1000;

    // Detect error state transitions for RTO calculation
    // Note: K6 doesn't expose per-request error state inline easily,
    // so RTO is tracked via the error_rate metric and manual observation.
    // For precise RTO, correlate timestamps from the JSON output:
    //   - First timestamp where error_rate spikes = failure start
    //   - First timestamp where error_rate returns to 0 = recovery
    //   - RTO = recovery - failure start

    // Record iteration duration as a proxy for health monitoring
    // Abnormally long iterations (>10s) indicate degraded state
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
    const summary = {
        failover: {
            rto_p95: rtoData ? rtoData.values['p(95)'] : 'N/A',
            rto_avg: rtoData ? rtoData.values.avg : 'N/A',
            rto_max: rtoData ? rtoData.values.max : 'N/A',
            first_error: firstErrorTimestamp
                ? new Date(firstErrorTimestamp).toISOString()
                : 'No errors detected',
            first_recovery: firstRecoveryTimestamp
                ? new Date(firstRecoveryTimestamp).toISOString()
                : 'No recovery detected',
        },
    };

    return {
        stdout: JSON.stringify(summary, null, 2) + '\n',
    };
}
