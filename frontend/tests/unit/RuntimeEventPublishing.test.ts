import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { DomainEvent } from '../../src/core/events/DomainEvent';
import { RuntimeEvent } from '../../src/core/events/RuntimeEvent';
import type { Scenario } from '../../src/core/domain/Scenario';
import { ScenarioRepository } from '../../src/core/repositories/ScenarioRepository';
import { StoryEngine } from '../../src/core/runtime/engine/StoryEngine';
import { RuntimeKernel } from '../../src/core/runtime/kernel/RuntimeKernel';
import { WorkspaceModule } from '../../src/core/runtime/modules/WorkspaceModule';
import { ReplayVerifierCore } from '../../src/core/runtime/replay/ReplayVerifierCore';
import { SnapshotHasher } from '../../src/core/runtime/replay/SnapshotHasher';
import { DemoController } from '../../src/demo/DemoController';

function recordEvents(kernel: RuntimeKernel): DomainEvent[] {
    const events: DomainEvent[] = [];
    kernel.context.eventBus.subscribeAll((event: DomainEvent) => { events.push(event); });
    return events;
}

describe('runtime components publish through the EventBus', () => {
    beforeEach(() => { vi.useFakeTimers(); });
    afterEach(() => { vi.useRealTimers(); });

    it('WorkspaceModule transitions when a request event arrives', async () => {
        const kernel = new RuntimeKernel({});
        const workspace = new WorkspaceModule();
        await workspace.initialize(kernel.context);
        const events = recordEvents(kernel);

        void kernel.context.eventBus.publish(
            new RuntimeEvent('WorkspaceTransitionRequested', 'test', { to: 'coding', reason: 'manual' })
        );
        await vi.advanceTimersByTimeAsync(300);

        expect(workspace.getActiveWorkspace()).toBe('coding');
        expect(events.map(e => e.type).sort()).toEqual([
            'WorkspaceTransitionCompleted',
            'WorkspaceTransitionRequested',
            'WorkspaceTransitionStarted',
        ]);
    });

    it('WorkspaceModule reports an invalid request', async () => {
        const kernel = new RuntimeKernel({});
        const workspace = new WorkspaceModule();
        await workspace.initialize(kernel.context);
        const events = recordEvents(kernel);

        await kernel.context.eventBus.publish(new RuntimeEvent('WorkspaceTransitionRequested', 'test'));

        expect(events.map(e => e.type)).toContain('WorkspaceTransitionFailed');
        expect(workspace.getActiveWorkspace()).toBe('system');
    });

    it('StoryEngine publishes commands and resumes on the awaited event', async () => {
        const scenario: Scenario = {
            id: 's', title: 'S', chapters: [],
            candidate: { name: 'n', roleTarget: 'r', experienceLevel: 'e' },
            steps: [
                { id: '1', chapterId: 'c', command: { type: 'SpeakCommand', payload: { text: 'hi' } } },
                { id: '2', chapterId: 'c', waitFor: 'Ready', command: { type: 'CompleteInterviewCommand' } },
            ],
        };
        const kernel = new RuntimeKernel({});
        const events = recordEvents(kernel);
        const engine = new StoryEngine(kernel.context, new ScenarioRepository({ loadScenario: async () => scenario }));

        await engine.loadAndStart('s');
        expect(events.map(e => e.type)).toEqual(['SpeakCommand']);
        expect(events[0].payload).toEqual({ text: 'hi' });
        expect(engine.getState().waitingFor).toBe('Ready');

        await kernel.context.eventBus.publish(new RuntimeEvent('Ready', 'test'));
        expect(events.map(e => e.type)).toContain('CompleteInterviewCommand');
        expect(engine.getState().isRunning).toBe(false);
    });

    it('ReplayVerifierCore dispatches recorded ticks', async () => {
        const kernel = new RuntimeKernel({});
        const events = recordEvents(kernel);
        const event = { type: 'Recorded', payload: { a: 1 } };
        const session = {
            schema: 'intervux-replay-v1', runtimeVersion: '1.0.0', scenario: 's', seed: 1,
            generatedAt: '', platform: { frontend: 'test' },
            timeline: [{
                tick: 1, event,
                eventHash: await SnapshotHasher.hash(event),
                snapshotHash: await SnapshotHasher.hash(kernel.snapshot()),
            }],
        };

        await expect(new ReplayVerifierCore(kernel, session).verify()).resolves.toBe(true);
        expect(events.map(e => [e.type, e.payload])).toEqual([['Recorded', { a: 1 }]]);
    });

    it.each(['command', 'event'] as const)('ReplayVerifierCore waits for async %s handlers before hashing', async (kind) => {
        vi.useRealTimers();
        const kernel = new RuntimeKernel({});
        const state = { done: false };
        vi.spyOn(kernel, 'snapshot').mockImplementation(() => ({ ...state }));
        kernel.context.eventBus.subscribe('Recorded', async () => {
            await new Promise(resolve => setTimeout(resolve, 20));
            state.done = true;
        });
        const recorded = { type: 'Recorded', payload: {} };
        const session = {
            schema: 'intervux-replay-v1', runtimeVersion: '1.0.0', scenario: 's', seed: 1,
            generatedAt: '', platform: { frontend: 'test' },
            timeline: [{
                tick: 1, [kind]: recorded,
                [`${kind}Hash`]: await SnapshotHasher.hash(recorded),
                snapshotHash: await SnapshotHasher.hash({ done: true }),
            }],
        };

        await expect(new ReplayVerifierCore(kernel, session).verify()).resolves.toBe(true);
    });

    it('DemoController publishes scheduled events', async () => {
        const kernel = new RuntimeKernel({});
        const events = recordEvents(kernel);
        const controller = new DemoController(kernel.context.eventBus);
        controller.loadScenario({
            scenario_id: 's', title: 'S',
            candidate: { name: 'n', role_target: 'r', experience_level: 'e' },
            journey: { stages: [] }, completionReport: null,
            events: [{ trigger_delay_ms: 100, event_type: 'Scheduled', payload: { b: 2 } }],
        });

        controller.start();
        await vi.advanceTimersByTimeAsync(100);
        controller.stop();

        expect(events.map(e => [e.type, e.payload])).toEqual([['Scheduled', { b: 2 }]]);
    });
});
