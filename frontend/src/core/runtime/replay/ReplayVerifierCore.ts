import { RuntimeKernel } from "../kernel/RuntimeKernel";
import type { DemoSessionReplay } from "./ReplayTypes";
import { RuntimeEvent } from "../../events/RuntimeEvent";
import { SnapshotHasher } from "./SnapshotHasher";
import { ReplayMismatchError } from "./ReplayMismatch";

export class ReplayVerifierCore {
    private kernel: RuntimeKernel;
    private session: DemoSessionReplay;

    constructor(kernel: RuntimeKernel, session: DemoSessionReplay) {
        this.kernel = kernel;
        this.session = session;
    }

    public async verify(): Promise<boolean> {
        for (const tick of this.session.timeline) {
            
            // 1. Verify Command OR Event Hash parity BEFORE executing
            if (tick.command) {
                const commandHash = await SnapshotHasher.hash(tick.command);
                if (commandHash !== tick.commandHash) {
                    throw new ReplayMismatchError(tick.tick, "command", tick.commandHash!, commandHash);
                }
                
                // Dispatch Command
                await this.kernel.context.eventBus.publish(new RuntimeEvent(tick.command.type, "ReplayVerifier", tick.command.payload));
            } 
            else if (tick.event) {
                const eventHash = await SnapshotHasher.hash(tick.event);
                if (eventHash !== tick.eventHash) {
                    throw new ReplayMismatchError(tick.tick, "event", tick.eventHash!, eventHash);
                }

                // Dispatch Event
                await this.kernel.context.eventBus.publish(new RuntimeEvent(tick.event.type, "ReplayVerifier", tick.event.payload));
            }

            // 2. Verify Snapshot parity AFTER executing
            const actualSnapshotHash = await SnapshotHasher.hash(this.kernel.snapshot());
            if (actualSnapshotHash !== tick.snapshotHash) {
                throw new ReplayMismatchError(tick.tick, "snapshot", tick.snapshotHash, actualSnapshotHash);
            }
        }

        return true;
    }
}
