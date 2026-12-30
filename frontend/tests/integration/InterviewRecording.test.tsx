import { act, useEffect } from 'react';
import { createRoot } from 'react-dom/client';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { InterviewSessionProvider, useInterviewSession } from '../../src/providers/InterviewSessionProvider';

class FakeSocket {
    static OPEN = 1;
    static last: FakeSocket;
    readyState = 1;
    sent: unknown[] = [];
    onopen: (() => void) | null = null;
    onmessage: ((event: { data: string }) => void) | null = null;
    constructor() { FakeSocket.last = this; }
    send(data: unknown) { this.sent.push(data); }
    close() { this.readyState = 3; }
}

class FakeStream {
    constructor(private tracks: { kind: string; stop(): void }[]) {}
    getTracks() { return this.tracks; }
    getAudioTracks() { return this.tracks.filter(t => t.kind === 'audio'); }
}

class FakeRecorder {
    static isTypeSupported = () => true;
    state = 'inactive';
    ondataavailable: ((event: { data: Blob }) => void) | null = null;
    onstop: (() => void) | null = null;
    constructor(private stream: FakeStream) {}
    start() {
        // Browsers refuse to record a stream with video as audio/webm.
        if (this.stream.getTracks().some(t => t.kind !== 'audio')) throw new Error('error starting the MediaRecorder');
        this.state = 'recording';
        this.emit();
    }
    private emit() {
        const data = { size: 3, arrayBuffer: async () => new ArrayBuffer(3) } as Blob;
        this.ondataavailable?.({ data });
    }
    stop() { this.state = 'inactive'; this.emit(); this.onstop?.(); }
}

// Reacts to the stage the way InterviewPage does.
function Recorder() {
    const { stage, startAudioStream, stopAudioStream, endAnswer, isRecording } = useInterviewSession();
    useEffect(() => {
        if (stage === 'LISTENING') void startAudioStream();
        else stopAudioStream();
    }, [stage, startAudioStream, stopAudioStream]);
    return <button onClick={endAnswer}>{isRecording ? 'recording' : 'idle'}</button>;
}

beforeEach(() => {
    vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true);
    vi.stubGlobal('WebSocket', FakeSocket);
    vi.stubGlobal('MediaStream', FakeStream);
    vi.stubGlobal('MediaRecorder', FakeRecorder);
    Object.defineProperty(navigator, 'mediaDevices', {
        configurable: true,
        value: { getUserMedia: async () => new FakeStream([{ kind: 'audio', stop() {} }, { kind: 'video', stop() {} }]) },
    });
});
afterEach(() => {
    vi.unstubAllGlobals();
    Reflect.deleteProperty(navigator, 'mediaDevices');
});

it('records and sends audio while the interview is listening', async () => {
    const container = document.createElement('div');
    document.body.append(container);
    const root = createRoot(container);
    await act(async () => { root.render(<InterviewSessionProvider><Recorder /></InterviewSessionProvider>); });
    const socket = FakeSocket.last;
    const phase = (name: string) => act(async () => {
        socket.onmessage?.({ data: JSON.stringify({ type: 'PHASE_CHANGE', phase: name }) });
    });
    await act(async () => { socket.onopen?.(); });

    await phase('QUESTION');
    expect(container.textContent).toBe('idle');

    await phase('LISTENING');
    expect(container.textContent).toBe('recording');
    expect(socket.sent.filter(m => typeof m !== 'string')).toHaveLength(1);

    // Ending the answer flushes the last chunk, which must arrive before stream_end.
    await act(async () => { container.querySelector('button')!.click(); });
    expect(container.textContent).toBe('idle');
    expect(socket.sent.map(m => typeof m === 'string' ? JSON.parse(m).type : 'audio'))
        .toEqual(['audio', 'audio', 'stream_end']);

    await act(async () => { root.unmount(); });
    container.remove();
});
