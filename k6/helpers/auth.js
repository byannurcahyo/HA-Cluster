import http from 'k6/http';
import { check, sleep } from 'k6';
import { SharedArray } from 'k6/data';
import exec from 'k6/execution';
import { BASE_URL, LOGIN_URL, TOPOLOGY } from '../config/env.js';
import { loginLatency, errorRate, loginFailureRate } from './metrics.js';

const NUM_DB_NODES = 3;

export const users = new SharedArray('users', function () {
    const userList = [];
    for (let i = 1; i <= 2200; i++) {
        const username = `student${i}`;
        userList.push({ username: username, password: 'password123' });
    }
    return userList;
});

/**
 * Login to TCExam as the given user.
 *
 * Uses manual redirect handling with a backoff between POST and GET
 * to give logical replication time to propagate session data.
 * This ensures read-after-write consistency across all topologies.
 *
 * Returns the HTTP response (session cookie is stored in the VU cookie jar).
 */
export function login(username, password) {
    const payload = {
        xuser_name: username,
        xuser_password: password,
        logaction: 'login',
    };

    const start = Date.now();

    // Step 1: POST login — do NOT follow redirects (handle manually)
    let res = http.post(LOGIN_URL, payload, { redirects: 0, timeout: '60s' });

    // Step 2: Follow redirect manually with backoff
    // This gives replication time to propagate session data before the GET
    let status = res.status;
    let body = res.body;
    for (let attempt = 0; attempt < 3; attempt++) {
        if (status !== 302 && status !== 303 && status !== 307 && status !== 308) {
            break;
        }
        const loc = res.headers.Location || res.headers.location;
        if (!loc) break;
        sleep(0.3 + attempt * 0.3);
        res = http.get(loc, { redirects: 0, timeout: '60s' });
        status = res.status;
        body = res.body;
    }

    const elapsed = Date.now() - start;
    loginLatency.add(elapsed);

    const ok = check({ status, body, cookies: res.cookies }, {
        'login successful': (r) =>
            r.status === 200 && r.body &&
            (r.body.includes('Test List') || r.body.includes('ENTER') || !r.body.includes('logaction')),
        'session cookie set': (r) =>
            r.cookies && Object.keys(r.cookies).length > 0,
    });

    errorRate.add(ok ? 0 : 1);
    loginFailureRate.add(ok ? 0 : 1);

    return { status, body, cookies: res.cookies };
}

/**
 * Pick a random user from the pre-seeded list.
 */
export function randomUser() {
    const idx = Math.floor(Math.random() * users.length);
    return users[idx];
}

/**
 * Deterministic user assignment per VU to avoid session collisions.
 * With 2200 seeded users and max 2000 VUs, each VU gets a stable account
 * with 200 spare accounts for headroom.
 *
 * For MM topologies in multi-writer mode, users are partitioned into
 * ownership domains (shards) aligned with DB nodes. This means:
 *   students 1-733   → ownership domain node1
 *   students 734-1466 → ownership domain node2
 *   students 1467-2200→ ownership domain node3
 *
 * When HAProxy round-robins across all nodes, writes from a user in
 * domain N may land on any node, but conflicts are reduced because
 * each user's writes cluster in their ownership domain.
 */
export function userForVu() {
    if (users.length === 0) {
        return { username: 'student1', password: 'password123', userIndex: 0, ownerNode: 0 };
    }
    const vuId = exec.vu && exec.vu.idInTest ? exec.vu.idInTest : 1;
    const idx = (vuId - 1) % users.length;
    const ownerNode = ownershipNodeForUser(idx);
    return { ...users[idx], userIndex: idx, ownerNode };
}

/**
 * Get the ownership node index (0-based) for a given user index.
 * In MM multi-writer, user writes are partitioned across 3 ownership domains.
 */
export function ownershipNodeForUser(userIndex) {
    const shardSize = Math.ceil(users.length / NUM_DB_NODES);
    return Math.min(Math.floor(userIndex / shardSize), NUM_DB_NODES - 1);
}

export function logout() {
    const url = `${BASE_URL}/public/code/tce_logout.php`;
    const res = http.get(url, { redirects: 3, timeout: '30s' });
    check(res, {
        'logout completed': (r) => r.status === 200 || r.status === 302,
    });
}
