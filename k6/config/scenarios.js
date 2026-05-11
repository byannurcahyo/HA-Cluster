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

const _fVus = parseInt(typeof __ENV !== 'undefined' ? (__ENV.VUS || '1000') : '1000', 10);
const _fRampUp = Math.min(10, Math.max(3, Math.ceil(_fVus / 200)));
const _fSustained = 45 - _fRampUp - 5;

export const failoverScenario = {
    failover_load: {
        executor: 'ramping-vus',
        startVUs: 0,
        stages: [
            { duration: `${_fRampUp}m`, target: _fVus },
            { duration: `${_fSustained}m`, target: _fVus },
            { duration: '5m', target: 0 },
        ],
        gracefulRampDown: '30s',
    },
};

const _fsVus = parseInt(typeof __ENV !== 'undefined' ? (__ENV.VUS || '200') : '200', 10);

export const failoverSmokeScenario = {
    failover_smoke: {
        executor: 'ramping-vus',
        startVUs: 0,
        stages: [
            { duration: '30s', target: _fsVus },
            { duration: '9m', target: _fsVus },
            { duration: '30s', target: 0 },
        ],
        gracefulRampDown: '10s',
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
    'failover-smoke': failoverSmokeScenario,
    stress: stressScenario,
};

export default scenarios;
