import { act } from 'react';
import { createRoot } from 'react-dom/client';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

const authFetch = vi.hoisted(() => vi.fn());
vi.mock('../../src/hooks/authFetch', () => ({ authFetch }));

import CandidateJobs from '../../src/pages/CandidateJobs';

const job = { id: 'job-1', title: 'Python Engineer', description: '', required_skills: ['Python', 'AWS'], experience_level: 'mid', location: null, employment_type: 'full-time', application: null };
const selected = { score: 80, selected: true, missing_skills: ['AWS'], interview_status: 'scheduled' };

let listed: unknown[];
let resume: string | null;
let refusal: Error | null;

beforeEach(() => {
    vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true);
    listed = [job];
    resume = '/r.pdf';
    refusal = null;
    authFetch.mockImplementation(async (url: string) => {
        if (url === '/api/candidate/jobs?limit=100') return listed;
        if (url === '/api/candidate/profile') return { skills: ['Python'], experience_years: 3, resume_url: resume };
        if (url === '/api/candidate/jobs/job-1/apply') {
            if (refusal) throw refusal;
            listed = [{ ...job, application: selected }];
            return selected;
        }
        throw new Error(`Unexpected request: ${url}`);
    });
});
afterEach(() => { vi.unstubAllGlobals(); authFetch.mockReset(); });

async function open() {
    const container = document.body.appendChild(document.createElement('div'));
    await act(async () => { createRoot(container).render(<MemoryRouter><CandidateJobs /></MemoryRouter>); });
    return container;
}
const applyButton = (page: Element) => page.querySelector<HTMLButtonElement>('[aria-label="Apply to Python Engineer"]');

it('applies and leads a selected candidate to the interview', async () => {
    const page = await open();
    await act(async () => { applyButton(page)!.click(); });
    expect(page.textContent).toContain('You are selected for an interview (match score 80 of 100)');
    expect(page.textContent).toContain('Not found in your profile: AWS');
    expect(page.querySelector('a[href="/interviews"]')).not.toBeNull();
    expect(applyButton(page)).toBeNull();
    expect(document.activeElement).toBe(page.querySelector('[role="status"]'));
});

it('shows why an application was refused', async () => {
    refusal = new Error('The recruiter has already invited you to this job.');
    const page = await open();
    await act(async () => { applyButton(page)!.click(); });
    expect(page.querySelector('[role="alert"]')!.textContent).toContain('already invited');
    expect(applyButton(page)!.disabled).toBe(false);
});

it('needs a resume first', async () => {
    resume = null;
    const page = await open();
    expect(applyButton(page)!.disabled).toBe(true);
    expect(page.textContent).toContain('Upload your resume on the Profile page');
});

it('offers no interview to someone below the pass mark', async () => {
    listed = [{ ...job, application: { score: 20, selected: false, missing_skills: ['AWS'], interview_status: null } }];
    const page = await open();
    expect(page.textContent).toContain('Applied, but not selected');
    expect(page.querySelector('a[href="/interviews"]')).toBeNull();
});
