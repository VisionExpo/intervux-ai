import { act } from 'react';
import { createRoot } from 'react-dom/client';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

const authFetch = vi.hoisted(() => vi.fn());
vi.mock('../../src/hooks/authFetch', () => ({ authFetch }));

import RecruiterJobPage from '../../src/recruiter/RecruiterJobPage';
import RecruiterJobsPage from '../../src/recruiter/RecruiterJobsPage';

const job = { id: 'job-1', title: 'Python Engineer', description: '', required_skills: ['Python'], experience_level: 'mid', pass_mark: 70, status: 'active', created_at: '2026-12-30T10:00:00' };
const person = { id: 'c-1', name: 'Asha', email: 'asha@example.test', role: 'Python Engineer', status: 'invited', interview_link: null, interview_id: null, score: null };
const PEOPLE = 'GET /api/candidates?limit=100&job_post_id=job-1';
const APPLICANTS = 'GET /api/job-posts/job-1/applications?limit=100';

beforeEach(() => { vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true); });
afterEach(() => { vi.unstubAllGlobals(); authFetch.mockReset(); });

/** Answers by "METHOD path"; anything else is an error. */
function serve(answers: Record<string, unknown>) {
    authFetch.mockImplementation(async (url: string, options?: RequestInit) => {
        const key = `${options?.method ?? 'GET'} ${url}`;
        const answer = key in answers ? answers[key] : new Error(`Unexpected request: ${key}`);
        if (answer instanceof Error) throw answer;
        return answer;
    });
}

async function render(path: string) {
    const container = document.createElement('div');
    await act(async () => {
        createRoot(container).render(
            <MemoryRouter initialEntries={[path]}>
                <Routes>
                    <Route path="/jobs" element={<RecruiterJobsPage />} />
                    <Route path="/jobs/:jobId" element={<RecruiterJobPage />} />
                </Routes>
            </MemoryRouter>,
        );
    });
    return container;
}

async function fill(root: Element, selector: string, value: string) {
    const input = root.querySelector<HTMLInputElement>(selector)!;
    await act(async () => {
        Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(input, value);
        input.dispatchEvent(new Event('input', { bubbles: true }));
    });
}

const submit = (root: Element) => act(async () => {
    root.querySelector('form')!.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
});

const posted = () => JSON.parse(authFetch.mock.calls.find(([, options]) => options?.method === 'POST')![1].body);

it('creates an open job from the form and goes to it', async () => {
    serve({ 'GET /api/job-posts?limit=100': [], 'POST /api/job-posts': job, 'GET /api/job-posts/job-1': job, [PEOPLE]: [], [APPLICANTS]: [] });
    const page = await render('/jobs');
    await fill(page, '#job-title', 'Python Engineer');
    await fill(page, '#required-skills', 'Python, , SQL ');
    await submit(page);
    expect(posted()).toEqual({ title: 'Python Engineer', description: '', required_skills: ['Python', 'SQL'], experience_level: 'mid', pass_mark: 70, status: 'active' });
    expect(page.textContent).toContain('Nobody has been invited to this job yet.');
});

it('invites a person and shows a link that opens the app', async () => {
    serve({
        'GET /api/job-posts/job-1': job, [PEOPLE]: [], [APPLICANTS]: [],
        'POST /api/candidates/invite': person,
        'POST /api/candidates/c-1/generate-link': { interview_link: '/invite/tok' },
    });
    const page = await render('/jobs/job-1');
    await fill(page, '#name', 'Asha');
    await fill(page, '#email', 'asha@example.test');
    await submit(page);
    expect(posted()).toEqual({ name: 'Asha', email: 'asha@example.test', role: 'Python Engineer', job_post_id: 'job-1' });
    expect(page.querySelector<HTMLInputElement>('[aria-label="Invite link"]')!.value).toMatch(/^http.*\/#\/invite\/tok$/);
});

it('shows why an invite was refused and keeps what was typed', async () => {
    serve({ 'GET /api/job-posts/job-1': job, [PEOPLE]: [], [APPLICANTS]: [], 'POST /api/candidates/invite': new Error('asha@example.test is already invited to this job.') });
    const page = await render('/jobs/job-1');
    await fill(page, '#name', 'Asha');
    await fill(page, '#email', 'asha@example.test');
    await submit(page);
    expect(page.textContent).toContain('already invited to this job');
    expect(page.querySelector<HTMLInputElement>('#email')!.value).toBe('asha@example.test');
});

it('offers the right next step for each person', async () => {
    serve({
        'GET /api/job-posts/job-1': { ...job, status: 'closed' },
        [APPLICANTS]: [],
        [PEOPLE]: [
            { ...person, id: '1', interview_link: '/invite/a' },
            { ...person, id: '2' },
            { ...person, id: '3', status: 'scheduled' },
            { ...person, id: '4', status: 'completed', interview_id: 'int-1', score: 75 },
        ],
    });
    const page = await render('/jobs/job-1');
    const steps = [...page.querySelectorAll('tbody tr')].map((row) => row.lastElementChild!.textContent);
    expect(steps).toEqual(['Show link', 'Create new link', 'Waiting for the interview', 'View report']);
    expect(page.querySelector('form')).toBeNull();
    expect(page.textContent).toContain('Reopen job');
});

it('shows applicants with their result and turns applications off', async () => {
    const applicant = { id: 'a-1', name: 'Asha', email: 'asha@example.test', score: 90, pass_mark: 70, matched_skills: ['Python'], missing_skills: [], selected: true, created_at: '2026-12-30T10:00:00' };
    serve({
        'GET /api/job-posts/job-1': job, [PEOPLE]: [],
        [APPLICANTS]: [applicant, { ...applicant, id: 'a-2', name: 'Ben', score: 20, missing_skills: ['Python'], selected: false }],
        'PUT /api/job-posts/job-1': { ...job, pass_mark: null },
    });
    const page = await render('/jobs/job-1');
    const rows = [...page.querySelectorAll('tbody tr')].map((row) => row.textContent);
    expect(rows[0]).toContain('90noneSelected');
    expect(rows[1]).toContain('20PythonBelow 70');

    await act(async () => { [...page.querySelectorAll('button')].find((b) => b.textContent === 'Change skills and pass mark')!.click(); });
    await fill(page, '#pass-mark', '');
    await submit(page);
    const [, options] = authFetch.mock.calls.find(([, sent]) => sent?.method === 'PUT')!;
    expect(JSON.parse(options.body)).toEqual({ required_skills: ['Python'], experience_level: 'mid', pass_mark: null });
});
