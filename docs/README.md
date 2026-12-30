# Documentation

Start with the [project README](../README.md) to install and run Intervux AI.

## Current

- [Architecture](ARCHITECTURE.md): how the running system works, taken from the code.
- [Developer workflow](dev-flow.md): everyday commands, ports, and settings.
- [Remediation plan](INTERVUX_AI_REMEDIATION_PLAN.md): completed and open work.

## Component notes

These notes mix current and planned behaviour. Where they differ from
[Architecture](ARCHITECTURE.md), follow that page.

- [Backend](backend.md)
- [Frontend](frontend.md)
- [Database](database.md)
- [Interview engine](interview-engine.md)
- [Evaluation pipeline](evaluation-pipeline.md)
- [LLM layer](llm-layer.md)

## Design records

- [High-level design](HLD_Intervux_AI.docx) and [low-level design](LLD_Intervux_AI.docx): early drafts, not updated with the code.
- Decision records: [runtime](architecture/ADR-001-runtime.md), [event bus](architecture/ADR-002-eventbus.md), [dashboard](architecture/ADR-003-dashboard.md), [projections](architecture/ADR-004-projections.md), [repositories](architecture/ADR-005-repositories.md), [runtime modules](architecture/ADR-006-runtime-modules.md), [state machines](architecture/ADR-007-state-machines.md), and the [interview aggregate](../backend/docs/adr/ADR-008-Interview-Aggregate.md).
- [Frontend decisions](../frontend/docs/ARCHITECTURE_DECISIONS.md)
