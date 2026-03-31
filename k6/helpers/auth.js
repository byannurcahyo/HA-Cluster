import http from 'k6/http';
import { check } from 'k6';
import { SharedArray } from 'k6/data';
import { LOGIN_URL } from '../config/env.js';
import { loginLatency, errorRate, activeSessions } from './metrics.js';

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
 * Returns the HTTP response (session cookie is stored in the VU cookie jar).
 */
export function login(username, password) {
    const payload = {
        xuser_name: username,
        xuser_password: password,
        logaction: 'login',
    };
    const params = { redirects: 5, timeout: '30s' };

    const start = Date.now();
    const res = http.post(LOGIN_URL, payload, params);
    const elapsed = Date.now() - start;

    loginLatency.add(elapsed);

    // Login is successful if we see the "Test List" page after redirects.
    // The check for 'logaction' absence catches the redirect page (title "ENTER")
    // which doesn't have the login form.
    const ok = check(res, {
        'login successful': (r) => 
            r.status === 200 && r.body && 
            (r.body.includes('Test List') || r.body.includes('ENTER') || !r.body.includes('logaction')),
        'session cookie set': (r) =>
            r.cookies && Object.keys(r.cookies).length > 0,
    });

    if (!ok) {
        errorRate.add(1);
    } else {
        errorRate.add(0);
        activeSessions.add(1);
    }

    return res;
}

/**
 * Pick a random user from the pre-seeded list.
 */
export function randomUser() {
    const idx = Math.floor(Math.random() * users.length);
    return users[idx];
}
