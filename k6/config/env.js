// Environment configuration
// Default to core server (application + HAProxy for DB routing)
// IMPORTANT: Use domain name instead of IP to match TCExam's K_PATH_HOST setting
// This ensures session cookies work correctly after redirects
export const BASE_URL = __ENV.BASE_URL || 'http://core.byannurcahyo.my.id';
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
