/**
 * Global threshold definitions for all K6 scenarios.
 *
 * Spec requirements:
 *   - p95 response time < 1000ms
 *   - Error rate < 0.5%
 *   - TPS >= 500
 */

export const globalThresholds = {
    http_req_duration: ['p(95)<1000'],
    http_req_failed: ['rate<0.005'],
    error_rate: ['rate<0.005'],
    read_latency: ['p(95)<800'],
    write_latency: ['p(95)<1200'],
    login_latency: ['p(95)<1500'],
    read_success_rate: ['rate>0.995'],
    write_success_rate: ['rate>0.995'],
};

export const failoverThresholds = {
    ms: {
        http_req_duration: ['p(95)<2000'],
        http_req_failed: ['rate<0.05'],
        error_rate: ['rate<0.05'],
        read_success_rate: ['rate>0.95'],
        write_success_rate: ['rate>0.95'],
    },
    mm: {
        http_req_duration: ['p(95)<3000'],
        http_req_failed: ['rate<0.10'],
        error_rate: ['rate<0.10'],
        read_success_rate: ['rate>0.90'],
        write_success_rate: ['rate>0.90'],
    },
};

export const stressThresholds = {
    ms: {
        http_req_duration: [
            { threshold: 'p(95)<5000', abortOnFail: true, delayAbortEval: '30s' },
            'p(95)<1500',
        ],
        http_req_failed: [
            { threshold: 'rate<0.05', abortOnFail: true, delayAbortEval: '30s' },
            'rate<0.01',
        ],
        error_rate: [
            { threshold: 'rate<0.05', abortOnFail: true, delayAbortEval: '30s' },
            'rate<0.01',
        ],
        read_success_rate: ['rate>0.95'],
        write_success_rate: ['rate>0.95'],
    },
    mm: {
        http_req_duration: [
            { threshold: 'p(95)<5000', abortOnFail: true, delayAbortEval: '30s' },
            'p(95)<2000',
        ],
        http_req_failed: [
            { threshold: 'rate<0.10', abortOnFail: true, delayAbortEval: '30s' },
            'rate<0.05',
        ],
        error_rate: [
            { threshold: 'rate<0.10', abortOnFail: true, delayAbortEval: '30s' },
            'rate<0.05',
        ],
        read_success_rate: ['rate>0.90'],
        write_success_rate: ['rate>0.90'],
    },
};

export function getFailoverThresholds(topology) {
    const isMm = topology && topology.startsWith('mm');
    const specific = isMm ? failoverThresholds.mm : failoverThresholds.ms;
    return Object.assign({}, globalThresholds, specific);
}

export function getBaselineThresholds() {
    return Object.assign({}, globalThresholds, {
        http_req_duration: ['p(95)<1000'],
        http_req_failed: ['rate<0.005'],
        error_rate: ['rate<0.005'],
    });
}

export function getStressThresholds(topology) {
    const isMm = topology && topology.startsWith('mm');
    const specific = isMm ? stressThresholds.mm : stressThresholds.ms;
    return Object.assign({}, globalThresholds, specific);
}

export default globalThresholds;
