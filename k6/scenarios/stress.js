import { examWorkflow } from '../workflows/exam_workflow.js';
import { getStressThresholds } from '../thresholds.js';

// 5 escalating stages (0 -> 100 -> 500 -> 1000 -> 2000 -> 0). Each stage lasts
// total/5; total = __ENV.DURATION minutes (default 60, minimum enforced in run.sh).
const stressTotal = parseInt(__ENV.DURATION || '60', 10);
const stressTargets = [100, 500, 1000, 2000, 0];
const stageSeconds = Math.round((stressTotal * 60) / stressTargets.length);
const stageDuration = `${stageSeconds}s`;
const stages = stressTargets.map((target) => ({ duration: stageDuration, target }));

export const options = {
    scenarios: {
        stress: {
            executor: 'ramping-vus',
            startVUs: 0,
            stages,
            gracefulRampDown: '30s',
        },
    },
    thresholds: getStressThresholds(),
};

export default function () {
    examWorkflow();
}
