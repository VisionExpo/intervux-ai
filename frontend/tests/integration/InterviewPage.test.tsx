import { act } from 'react';
import { createRoot } from 'react-dom/client';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

const session = vi.hoisted(() => ({
    stage: 'CONNECTING', isConnected: true, lastEvaluation: null, finalReport: null, lastError: '',
    audioContextRef: { current: null },
    startAudioStream: () => {}, stopAudioStream: () => {}, uploadResume: async () => {},
}));
vi.mock('../../src/providers/InterviewSessionProvider', () => ({ useInterviewSession: () => session }));

// Only the page's own stage handling is under test, so its panels are stubbed.
vi.mock('../../src/components/interview', () => ({ CodingSandbox: () => null }));
vi.mock('../../src/utils/audioFeedback', () => ({
    audioFeedback: { listeningStart() {}, processing() {}, questionEnd() {}, interviewComplete() {}, dispose() {} },
}));
vi.mock('../../src/dashboard/adapters/QuestionCardAdapter', () => ({ QuestionCardAdapter: () => 'question card' }));
vi.mock('../../src/dashboard/adapters/TimelineAdapter', () => ({ TimelineAdapter: () => null }));
vi.mock('../../src/dashboard/adapters/CandidateMonitorAdapter', () => ({ CandidateMonitorAdapter: () => null }));
vi.mock('../../src/dashboard/adapters/InterviewerViewAdapter', () => ({ InterviewerViewAdapter: () => null }));
vi.mock('../../src/dashboard/adapters/VoiceControlAdapter', () => ({ VoiceControlAdapter: () => null }));
vi.mock('../../src/dashboard/adapters/CandidateInfoAdapter', () => ({ CandidateInfoAdapter: () => null }));
vi.mock('../../src/dashboard/adapters/InterviewProgressAdapter', () => ({ InterviewProgressAdapter: () => null }));

import InterviewPage from '../../src/pages/InterviewPage';

beforeEach(() => { vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true); });
afterEach(() => { vi.unstubAllGlobals(); });

it('stays up as the interview moves through its stages', async () => {
    const container = document.createElement('div');
    const root = createRoot(container);
    const show = async (stage: string) => {
        session.stage = stage;
        await act(async () => { root.render(<MemoryRouter><InterviewPage /></MemoryRouter>); });
        return container.textContent;
    };

    expect(await show('CONNECTING')).toContain('Connecting to Interview');
    expect(await show('WAITING_RESUME')).toContain('Upload Your Resume');
    expect(await show('ASKING_QUESTION')).toContain('question card');
    expect(await show('INTERVIEW_COMPLETE')).toContain('Interview Complete!');

    await act(async () => { root.unmount(); });
});
