import { act } from 'react';
import { createRoot } from 'react-dom/client';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

const authFetch = vi.hoisted(() => vi.fn());
vi.mock('../../src/hooks/authFetch', () => ({ authFetch, API_BASE_URL: '' }));
vi.mock('../../src/hooks/useAuth', () => ({ useAuth: () => ({ user: { role: 'candidate' } }) }));

import MessagesPage from '../../src/pages/MessagesPage';
import TalentPage from '../../src/recruiter/TalentPage';
import TalentProfilePage from '../../src/recruiter/TalentProfilePage';

const person = {
    id: 7, name: 'Asha', skills: ['Python'], experience_years: 3, education: null, github_url: null, linkedin_url: null,
    has_resume: true, email: null, can_message: false, interviews: [], invites: [] as unknown[],
};
const job = { id: 'job-1', title: 'Python Engineer', pass_mark: 70 };
let replies: Record<string, unknown>;
let refusal: Error | null;

beforeEach(() => {
    vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true);
    refusal = null;
    replies = { '/api/job-posts?limit=100&status=active': [job, { id: 'job-2', title: 'Invitation only', pass_mark: null }] };
    authFetch.mockImplementation(async (url: string, options?: RequestInit) => {
        if (options?.method === 'POST' && refusal) throw refusal;
        if (url in replies) return replies[url];
        throw new Error(`Unexpected request: ${url}`);
    });
});
afterEach(() => { vi.unstubAllGlobals(); authFetch.mockReset(); document.body.innerHTML = ''; });

async function open(path: string) {
    const container = document.body.appendChild(document.createElement('div'));
    await act(async () => {
        createRoot(container).render(
            <MemoryRouter initialEntries={[path]}>
                <Routes>
                    <Route path="/talent" element={<TalentPage />} />
                    <Route path="/talent/:profileId" element={<TalentProfilePage />} />
                    <Route path="/messages/:conversationId?" element={<MessagesPage />} />
                </Routes>
            </MemoryRouter>,
        );
    });
    return container;
}

async function fill(element: HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement, value: string) {
    await act(async () => {
        Object.getOwnPropertyDescriptor(Object.getPrototypeOf(element), 'value')!.set!.call(element, value);
        element.dispatchEvent(new Event(element instanceof HTMLSelectElement ? 'change' : 'input', { bubbles: true }));
    });
}
const submit = (form: Element) => act(async () => { form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })); });
const posts = () => authFetch.mock.calls.filter(([, options]) => options?.method === 'POST').map(([url, options]) => [url, JSON.parse(options.body)]);

it('searches the visible candidates', async () => {
    replies['/api/talent?limit=100&search='] = [person];
    replies['/api/talent?limit=100&search=c%2B%2B'] = [];
    const page = await open('/talent');
    expect(page.querySelector('a[href="/talent/7"]')!.textContent).toBe('Asha');
    await fill(page.querySelector('input')!, 'c++');
    await submit(page.querySelector('[role="search"]')!);
    expect(page.textContent).toContain('Nobody visible matches "c++".');
});

it('invites a candidate to apply, only to jobs that take applications', async () => {
    replies['/api/talent/7'] = person;
    replies['/api/talent/7/invite-to-apply'] = {};
    const page = await open('/talent/7');
    expect([...page.querySelectorAll('option')].map((option) => option.textContent)).toEqual(['Choose a job', 'Python Engineer']);
    expect(page.textContent).toContain('You can message Asha after they finish an interview');
    await fill(page.querySelector('select')!, 'job-1');
    replies['/api/talent/7'] = { ...person, invites: [{ job_post_id: 'job-1', job_title: 'Python Engineer', applied: false }] };
    await submit(page.querySelector('[aria-label="Invite to apply"]')!);
    expect(posts()).toEqual([['/api/talent/7/invite-to-apply', { job_post_id: 'job-1' }]]);
    expect(page.textContent).toContain('Python Engineer: invited, not applied yet');
});

it('shows why an invite was refused', async () => {
    replies['/api/talent/7'] = person;
    refusal = new Error('Asha has already applied to this job.');
    const page = await open('/talent/7');
    await fill(page.querySelector('select')!, 'job-1');
    await submit(page.querySelector('[aria-label="Invite to apply"]')!);
    expect(page.querySelector('[role="alert"]')!.textContent).toBe('Asha has already applied to this job.');
});

it('writes to an interviewed candidate and opens the conversation', async () => {
    replies['/api/talent/7'] = { ...person, can_message: true };
    replies['/api/messages/to-candidate/7'] = { conversation_id: 3 };
    replies['/api/messages/3'] = { id: 3, with_name: 'Asha', profile_id: 7, messages: [{ id: 1, mine: true, body: 'Hello', created_at: '2026-12-30T10:00:00' }] };
    const page = await open('/talent/7');
    await fill(page.querySelector('textarea')!, ' Hello ');
    await submit(page.querySelector('textarea')!.closest('form')!);
    expect(posts()).toEqual([['/api/messages/to-candidate/7', { body: 'Hello' }]]);
    expect(page.querySelector('[aria-label="Messages"]')!.textContent).toContain('Hello');
});

it('keeps the text of a reply that was not sent', async () => {
    replies['/api/messages/3'] = { id: 3, with_name: 'Rita', profile_id: null, messages: [] };
    refusal = new Error('Network down');
    const page = await open('/messages/3');
    await fill(page.querySelector('textarea')!, 'June works');
    await submit(page.querySelector('form')!);
    expect(page.querySelector('[role="alert"]')!.textContent).toBe('Network down');
    expect(page.querySelector('textarea')!.value).toBe('June works');
});

it('lists conversations with what is unread', async () => {
    replies['/api/messages?limit=100'] = [{ id: 3, with_name: 'Rita', last_message: 'Or June?', last_message_at: '2026-12-30T10:00:00', unread: 2 }];
    const page = await open('/messages');
    expect(page.querySelector('a[href="/messages/3"]')!.textContent).toContain('2 unread');
});
