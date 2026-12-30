import { act, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { RuntimeKernel } from '../../src/core/runtime/kernel/RuntimeKernel';
import { RuntimeProvider, useRuntime } from '../../src/providers/RuntimeProvider';

describe('RuntimeProvider', () => {
    let root: ReturnType<typeof createRoot>;
    const render = (node: ReactNode) => act(async () => { root.render(node); });

    beforeEach(() => {
        vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true);
        root = createRoot(document.createElement('div'));
    });
    afterEach(async () => {
        await act(async () => { root.unmount(); });
        vi.unstubAllGlobals();
    });

    it('gives children the same kernel on every render, including the first', async () => {
        const seen: RuntimeKernel[] = [];
        const Child = () => { seen.push(useRuntime()); return null; };

        await render(<RuntimeProvider><Child /></RuntimeProvider>);
        await render(<RuntimeProvider><Child /></RuntimeProvider>);

        expect(seen.length).toBeGreaterThan(1);
        expect(new Set(seen).size).toBe(1);
        expect(seen[0].context.registry.getModules().map(m => m.id)).toEqual([
            'StateModule', 'SessionModule', 'EventRecorder', 'workspace_module',
        ]);
        expect((window as unknown as { __runtimeKernel: RuntimeKernel }).__runtimeKernel).toBe(seen[0]);
    });
});
