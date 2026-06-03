export const smokeThresholds = {
    http_req_duration: ['p(95)<3000'],
    http_req_failed: ['rate<0.05'],
    error_rate: ['rate<0.05'],
    login_latency: ['p(95)<2000'],
    read_latency: ['p(95)<800'],
    write_latency: ['p(95)<1200'],
    read_success_rate: ['rate>0.995'],
    write_success_rate: ['rate>0.995'],
};

export const baselineThresholds = {
    http_req_duration: ['p(95)<1000'],
    http_req_failed: ['rate<0.005'],
    error_rate: ['rate<0.005'],
    login_latency: ['p(95)<2000'],
    read_latency: ['p(95)<800'],
    write_latency: ['p(95)<1200'],
    read_success_rate: ['rate>0.995'],
    write_success_rate: ['rate>0.995'],
};

export const failoverThresholds = {
    http_req_duration: ['p(95)<3000'],
    http_req_failed: ['rate<0.05'],
    error_rate: ['rate<0.05'],
    login_latency: ['p(95)<3000'],
    read_latency: ['p(95)<2500'],
    write_latency: ['p(95)<3500'],
    read_success_rate: ['rate>0.95'],
    write_success_rate: ['rate>0.95'],
};

export const stressThresholds = {
    http_req_duration: ['p(95)<5000', 'p(95)<2000'],
    http_req_failed: ['rate<0.05', 'rate<0.02'],
    error_rate: ['rate<0.05', 'rate<0.02'],
    login_latency: ['p(95)<10000', 'p(95)<5000'],
    read_latency: ['p(95)<8000', 'p(95)<3000'],
    write_latency: ['p(95)<8000', 'p(95)<3000'],
    read_success_rate: ['rate>0.95'],
    write_success_rate: ['rate>0.95'],
};

export function getBaselineThresholds() {
    return { ...baselineThresholds };
}

export function getFailoverThresholds() {
    return { ...failoverThresholds };
}

export function getStressThresholds() {
    return { ...stressThresholds };
}

export default baselineThresholds;
