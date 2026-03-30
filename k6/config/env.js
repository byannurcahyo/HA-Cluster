// Environment configuration
// Default to HA Cluster node1 IP with Nginx HTTP port (80)
export const BASE_URL = __ENV.BASE_URL || 'http://43.156.180.191';
export const TOPOLOGY = __ENV.TOPOLOGY || 'ms-ring';
export const SCENARIO = __ENV.SCENARIO || 'baseline';

// TCExam 16.x endpoints
// Login and exam list both go through index.php (index.php shows test list after login)
export const LOGIN_URL = `${BASE_URL}/public/code/index.php`;
export const EXAM_LIST_URL = `${BASE_URL}/public/code/index.php`;
export const EXAM_EXECUTE_URL = `${BASE_URL}/public/code/tce_test_execute.php`;

// Database endpoint (for direct checks)
export const DB_WRITE_HOST = `${BASE_URL}`;
export const DB_WRITE_PORT = 5000;
