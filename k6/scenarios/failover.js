import { examWorkflow } from '../workflows/exam_workflow.js';
import { getFailoverThresholds } from '../thresholds.js';

const vus = parseInt(__ENV.VUS || '1000', 10);
const rampUp = Math.min(10, Math.max(3, Math.ceil(vus / 200)));
const rampDown = 5;
const totalDuration = parseInt(__ENV.DURATION || '60', 10);
const sustained = Math.max(1, totalDuration - rampUp - rampDown);

export const options = {
    scenarios: {
        failover_load: {
            executor: 'ramping-vus',
            startVUs: 0,
            stages: [
                { duration: `${rampUp}m`, target: vus },
                { duration: `${sustained}m`, target: vus },
                { duration: `${rampDown}m`, target: 0 },
            ],
            gracefulRampDown: '30s',
        },
    },
    thresholds: getFailoverThresholds(),
};

export default function () {
    examWorkflow();
}
