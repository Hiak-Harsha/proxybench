# NEXUS — Product Specification

## Mission

Turn human intentions into completed, verified computer tasks across files, websites, desktop applications, and connected services — without requiring the user to learn an automation language or build workflow graphs by hand.

## Core Principle

**The AI decides what needs to be done; deterministic software components execute and verify it.**

## Target User & Operating Environment

- **Primary OS:** Windows 10/11 (64-bit), architected without Windows-only assumptions in core capability contracts.
- **Deployment:** Local-first desktop application with optional, strictly isolated cloud intelligence and remote worker extensions.
- **Offline Capability:** Local file automation, document processing, task history, and local Ollama inference work without internet access.

## Product Principles

| Principle | Engineering Implication |
|---|---|
| Outcome-oriented | Users specify results, not click sequences. |
| Local-first | Personal files and OS automation remain on-device. |
| Integration-first | Prefer APIs and structured interfaces over screen coordinates. |
| Autonomous but controlled | L0–L1 run automatically in scope; L2–L4 require policy/approval; L5 is denied. |
| Verifiable | Every significant operation checks actual side effects and stores evidence. |
| Recoverable | Persistent checkpoints and idempotency keys prevent duplicate side effects. |
| Extensible | New tools register via `CapabilityRegistry` without editing the core planner. |

## MVP First Vertical Slice (Implemented First)

1. Natural-language task submission (plus target directory context).
2. Intent interpretation & structured typed `ExecutionPlan` generation (Ollama local model with deterministic rule fallback).
3. Policy engine validation (L0–L5 risk classification, approved root confinement, SHA-256 bound approvals).
4. File automation engine (discovery, classification, dry-run preview, safe folder creation, move/copy with collision handling, verification).
5. Persistent SQLite (WAL) task/step/attempt/event/checkpoint/approval/verification store.
6. SSE real-time progress stream + Desktop Command Center UI (Dashboard, Command Center, Execution Workspace, Approval Center, History, Settings).
