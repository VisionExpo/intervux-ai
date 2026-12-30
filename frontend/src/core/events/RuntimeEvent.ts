import { DomainEvent, type DomainEventPayload } from './DomainEvent';

/**
 * Event raised inside the runtime by a component that only knows an event name
 * and payload, and is not tied to a backend interview session.
 */
export class RuntimeEvent extends DomainEvent {
    constructor(type: string, source: string, payload?: DomainEventPayload) {
        super(type, source, 'runtime', payload);
    }
}
