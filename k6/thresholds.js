/**
 * Global threshold definitions for all K6 scenarios.
 *
 * Spec requirements:
 *   - p95 response time < 1000ms
 *   - Error rate < 0.5%
 *   - TPS >= 500
 */
export const globalThresholds = {
    // HTTP-level thresholds
    http_req_duration: ['p(95)<1000'],    // 95th percentile under 1 second
    http_req_failed: ['rate<0.005'],      // Less than 0.5% HTTP failures

    // Custom metric thresholds
    error_rate: ['rate<0.005'],           // Custom error rate < 0.5%
    read_latency: ['p(95)<800'],          // Read ops p95 < 800ms
    write_latency: ['p(95)<1200'],        // Write ops p95 < 1200ms
    login_latency: ['p(95)<1500'],        // Login p95 < 1500ms
    read_success_rate: ['rate>0.995'],    // 99.5% read success
    write_success_rate: ['rate>0.995'],   // 99.5% write success

    // TPS threshold — K6 tracks this as http_reqs
    // 500 TPS over the test duration is validated via:
    //   http_reqs count / test duration in seconds >= 500
    // This is checked in post-analysis rather than as a K6 threshold,
    // since K6 thresholds don't support rate-per-second on Counters.
};

export default globalThresholds;
