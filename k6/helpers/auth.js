import http from 'k6/http';
import { check, sleep } from 'k6';
import { SharedArray } from 'k6/data';
import exec from 'k6/execution';
import { LOGIN_URL } from '../config/env.js';
import { loginLatency, errorRate } from './metrics.js';

// Pre-seeded user credentials (1000 students)
// Seeder creates: student1..student1000 with password "password123"
export const users = new SharedArray('users', function () {
    const userList = [];
    for (let i = 1; i <= 1000; i++) {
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
    let res = http.post(LOGIN_URL, payload, { redirects: 0, timeout: '30s' });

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
        sleep(1 + attempt * 0.5);
        res = http.get(loc, { redirects: 0, timeout: '30s' });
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
 * With 1000 seeded users and max 1000 VUs, each VU gets a stable account.
 */
export function userForVu() {
    if (users.length === 0) {
        return { username: 'student1', password: 'password123' };
    }
    const vuId = exec.vu && exec.vu.idInTest ? exec.vu.idInTest : 1;
    const idx = (vuId - 1) % users.length;
    return users[idx];
}
