// Scenario configuration objects for K6 load tests

const _bVus = parseInt(typeof __ENV !== 'undefined' ? (__ENV.VUS || '1000') : '1000', 10);
const _bRampUp = Math.min(10, Math.max(2, Math.ceil(_bVus / 100)));
const _bSustained = 50 - _bRampUp - 5;

export const baselineScenario = {
    baseline: {
        executor: 'ramping-vus',
        startVUs: 0,
        stages: [
            { duration: `${_bRampUp}m`, target: _bVus },
            { duration: `${_bSustained}m`, target: _bVus },
            { duration: '5m', target: 0 },
        ],
        gracefulRampDown: '30s',
    },
};

export const failoverScenario = {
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
};

export const stressScenario = {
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
};

export const scenarios = {
    baseline: baselineScenario,
    failover: failoverScenario,
    stress: stressScenario,
};

export default scenarios;
