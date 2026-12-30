import { act } from 'react';
import { createRoot } from 'react-dom/client';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

const authFetch = vi.hoisted(() => vi.fn());
vi.mock('../../src/hooks/authFetch', () => ({ authFetch }));
vi.mock('../../src/hooks/useAuth', () => ({ useAuth: () => ({ user: { role: 'candidate' } }) }));

import InviteLandingPage from '../../src/pages/InviteLandingPage';

beforeEach(() => { vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true); });
afterEach(() => { vi.unstubAllGlobals(); });

it('keeps the invitation open for a retry when accepting fails', async () => {
    authFetch.mockResolvedValueOnce({ candidate: { name: 'Asha', role: 'Engineer' }, job: null, status: 'invited' });
    const container = document.createElement('div');
    await act(async () => {
        createRoot(container).render(
            <MemoryRouter initialEntries={['/invite/abc']}>
                <Routes>
                    <Route path="/invite/:token" element={<InviteLandingPage />} />
                    <Route path="/interviews" element={<p>my interviews</p>} />
                </Routes>
            </MemoryRouter>,
        );
    });

    authFetch.mockRejectedValueOnce(new Error('Network down'));
    await act(async () => { container.querySelector('button')!.click(); });
    expect(container.textContent).toContain('Network down');
    expect(container.textContent).not.toContain('Invalid Invitation');

    authFetch.mockResolvedValueOnce({ message: 'Invitation accepted' });
    await act(async () => { container.querySelector('button')!.click(); });
    expect(container.textContent).toContain('my interviews');
});
