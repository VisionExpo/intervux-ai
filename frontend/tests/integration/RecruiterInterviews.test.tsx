import { act } from 'react';
import { createRoot } from 'react-dom/client';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

const authFetch = vi.hoisted(() => vi.fn());
vi.mock('../../src/hooks/authFetch', () => ({ authFetch }));

import RecruiterInterviewReportPage from '../../src/recruiter/RecruiterInterviewReportPage';
import RecruiterInterviewsPage from '../../src/recruiter/RecruiterInterviewsPage';

const interview = {
    id: 'int-1', candidate_id: 'cand-1', role: 'Python Engineer',
    overall_score: 70, technical_score: 80, communication_score: 65, problem_solving_score: 60,
    started_at: '2026-12-30T10:00:00', completed_at: '2026-12-30T10:20:00',
};

beforeEach(() => { vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true); });
afterEach(() => { vi.unstubAllGlobals(); authFetch.mockReset(); });

async function render(path: string) {
    const container = document.createElement('div');
    const root = createRoot(container);
    await act(async () => {
        root.render(
            <MemoryRouter initialEntries={[path]}>
                <Routes>
                    <Route path="/interviews" element={<RecruiterInterviewsPage />} />
                    <Route path="/recruiter/interviews/:interviewId" element={<RecruiterInterviewReportPage />} />
                </Routes>
            </MemoryRouter>,
        );
    });
    return container;
}

it('lists finished interviews with a link to each report', async () => {
    authFetch.mockResolvedValue([{ ...interview, candidate_name: 'Asha' }]);
    const page = await render('/interviews');
    expect(authFetch).toHaveBeenCalledWith('/api/interviews?limit=100');
    expect(page.textContent).toContain('Asha');
    expect(page.querySelector('a')?.getAttribute('href')).toBe('/recruiter/interviews/int-1');
});

it('shows the scores, questions and answers of one interview', async () => {
    authFetch.mockResolvedValue({
        candidate: { id: 'cand-1', name: 'Asha', email: 'asha@example.test', role: 'Python Engineer' },
        interview,
        questions: [{ id: 'q1', question: 'What is a decorator?', answer: 'A wrapper', score: 8, feedback: 'Clear' }],
    });
    const page = await render('/recruiter/interviews/int-1');
    expect(authFetch).toHaveBeenCalledWith('/api/interview/int-1');
    for (const text of ['Asha', 'What is a decorator?', 'A wrapper', '8.0 / 10', 'Clear']) {
        expect(page.textContent).toContain(text);
    }
});

it('shows the error when an interview is not available', async () => {
    authFetch.mockRejectedValue(new Error('Interview not found'));
    expect((await render('/recruiter/interviews/other')).textContent).toContain('Interview not found');
});
