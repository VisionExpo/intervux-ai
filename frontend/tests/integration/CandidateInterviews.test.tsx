import { act } from 'react';
import { createRoot } from 'react-dom/client';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

const authFetch = vi.hoisted(() => vi.fn());
vi.mock('../../src/hooks/authFetch', () => ({ authFetch }));

import Interviews from '../../src/pages/Interviews';

const row = { score: null, technical_score: null, communication_score: null, reasoning_score: null, status: 'abandoned', interview_number: 1, created_at: '2026-01-01T00:00:00', completed_at: null };

function Where() {
    const { pathname, search } = useLocation();
    return <p>{pathname + search}</p>;
}

async function open() {
    const container = document.createElement('div');
    await act(async () => {
        createRoot(container).render(
            <MemoryRouter initialEntries={['/interviews']}>
                <Routes>
                    <Route path="/interviews" element={<Interviews />} />
                    <Route path="/interview-session" element={<Where />} />
                </Routes>
            </MemoryRouter>,
        );
    });
    return container;
}

const button = (root: Element, text: string) =>
    [...root.querySelectorAll('button')].find((b) => b.textContent?.includes(text));

beforeEach(() => {
    vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true);
    authFetch.mockImplementation(async (url: string) => {
        if (url === '/api/candidate/mock-interview/history') return [
            { ...row, id: 1, session_id: 'mock-a', type: 'invited', role: 'Data Analyst' },
            { ...row, id: 2, session_id: 'mock-b', type: 'practice', role: null },
        ];
        if (url === '/api/candidate/invitations') return [{ id: 'inv-1', job_title: 'Python Engineer' }];
        if (url === '/api/candidate/invitations/inv-1/start') return { session_id: 'mock-direct' };
        return { mock_interviews_remaining: 0 };
    });
});
afterEach(() => { vi.unstubAllGlobals(); });

it('starts the interview for the job, even with no practice credits left', async () => {
    const page = await open();
    expect(page.textContent).toContain('Python Engineer');
    await act(async () => { button(page, 'Start job interview')!.click(); });
    expect(authFetch).toHaveBeenCalledWith('/api/candidate/invitations/inv-1/start', { method: 'POST' });
    expect(page.textContent).toContain('/interview-session?mock_session_id=mock-direct&type=invited');
});

it('names job interviews by role and offers a retry only for practice', async () => {
    const rows = [...(await open()).querySelectorAll('tbody tr')];
    expect(rows[0].textContent).toContain('Data Analyst');
    expect(button(rows[0], 'Retry')).toBeUndefined();
    expect(button(rows[1], 'Retry')).toBeDefined();
});
