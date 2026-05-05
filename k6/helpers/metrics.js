import { Trend, Rate, Counter, Gauge } from 'k6/metrics';

export const loginLatency = new Trend('login_latency', true);
export const readLatency = new Trend('read_latency', true);
export const writeLatency = new Trend('write_latency', true);
export const readSuccessRate = new Rate('read_success_rate');
export const writeSuccessRate = new Rate('write_success_rate');
export const errorRate = new Rate('error_rate');
export const failedRequests = new Counter('failed_requests');
export const totalReads = new Counter('total_reads');
export const totalWrites = new Counter('total_writes');
export const activeSessions = new Gauge('active_sessions');
export const failoverRTO = new Trend('failover_rto_seconds', true);
