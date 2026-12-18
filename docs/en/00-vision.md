# Boswell Vision

> Status: Draft · Last updated: 2026-12-18

## In one sentence

**Boswell is a "domain interpreter": a business user screen-records their work, the AI learns the workflow, and then answers the developer's questions in the business user's place.**

> About the name: James Boswell followed Samuel Johnson around and recorded what he said and did, which became his famous biography. Boswell, too, watches work happen and writes it down.

## Problem

For a company to go through AX (AI transformation), developers have to automate the work that business teams do. But the work gets handed over only through conversations and documents.

- **Developers don't know the domain.** "Write the daily cash report" alone says nothing about what data comes from where, or what rules decide how it is organized.
- **Business users struggle to explain.** The more routine a task is, the deeper its rules sit in muscle memory. A rule like "only count items whose status is Completed" doesn't come up until someone asks.
- **There's no one to ask.** When developers get stuck, the business user is busy, and asking the same thing twice feels awkward.
- **Results are hard to verify.** Developers have no reference for checking whether what they built turns the right input into the right output.

So developers keep wondering "what exactly am I supposed to do?", and automation either slows down or heads in the wrong direction.

## Who it's for

| User | What they do | What they get |
|---|---|---|
| **Business user** (accounting, management support, etc.) | Records the work, types notes about rules while recording, answers the AI's questions | Hands work over without long explanations |
| **Developer** | Reads the task spec, asks the AI questions, checks results with test cases | Understands the domain quickly and can check that the build is correct |

**First users:** people at our own company who are running an internal AX effort. The project will be open-sourced later.

## How it works

```
Business user                 Boswell (AI)                    Developer
    │                              │                              │
    ├─ Register task (name·goal·output) ▶                         │
    ├─ Screen recording + markers + files ▶                       │
    │                              ├─ Analyze steps, screens, data, decision points
    │◀── Ask about unclear parts ───┤                              │
    ├─ Answer ────────────────────▶│                              │
    │                              ├─ Generate task spec ────────▶│
    │                              │◀──── "Is this right for X?" ─┤
    │                              ├─ Answer with evidence (timestamps) ▶
    │◀── Ask again if AI doesn't know ┤                             │
```

## Output

Boswell produces a **Task Spec**: a structured document that both people and AI agents can read. It has three parts.

1. **Task spec**: goal, input → output, steps (with video evidence), rules, exceptions, open questions
2. **Verification examples (test cases)**: pairs of real input and real output captured in the recordings. Developers feed the same input to what they built and check that the output matches.
3. **Glossary**: explanations of the domain terms used in the task

The task spec works as the spec in SDD (spec-driven development), so it can be handed straight to a coding agent. **Recording → spec → implementation** becomes one continuous flow.

## Principles

1. **Not 100%, but much easier.** The AI organizes 80%, and people confirm the remaining 20%.
2. **The original is immutable. The interpretation is editable.** Raw recordings are never modified. Only the AI's interpretation (steps, rules) is edited.
3. **Every answer has evidence.** The AI's explanations always point to a specific moment in a recording, or to a note or answer from the business user.
4. **What people say outranks what the AI guesses.** Rules written by the business user are labeled "Confirmed" and outrank what was "Observed" in the video or files and what the AI "Inferred".
5. **When unsure, ask.** The AI doesn't fill gaps with guesses. It leaves them as questions.
6. **Users control their data.** Self-hosting, model choice, and masking are supported from the start.
7. **Understanding, not replay.** Boswell is not an RPA tool that copies clicks. It records the flow, the meaning, and input → output.

## Security and deployment

Work screens show sensitive information as-is: account numbers, balances, business partners. So these are part of the design from day one:

- **Self-hosting**: install and run it on your company's own servers.
- **Model choice**: pick which AI model to use. Through a gateway such as LiteLLM, connect any model with an OpenAI-compatible API, as well as in-house models.
- **Optional masking**: choose whether to mask sensitive information before sending it to the AI.

## Scope

**First version**
- Task registration, web-based screen recording with nothing to install, text markers during recording, input/output file attachments ([Recorder](02-recorder.md))
- AI analysis, and questions sent back to the business user
- Generation of the task spec, verification examples, and glossary
- A chat where developers ask questions about the spec

**Not for now**
- Voice recording and spoken narration (add later if needed)
- Automation code generation (understanding comes first; revisit once specs are accurate)
- A desktop recording app, click- and keystroke-level recording (not needed for understanding)

## Decision log

| Date | Decision | Reason |
|---|---|---|
| 2026-12-18 | Output = task spec + verification examples + glossary | Understanding is the bottleneck. Results can't be verified without input → output pairs |
| 2026-12-18 | One task = many recordings = one spec | Each recording is kept as its own case. The spec brings them together |
| 2026-12-18 | No voice at first | Less burden and complexity. Add later if needed |
| 2026-12-18 | Rules during recording are captured as text markers | Without voice, the "why" comes from markers and follow-up questions |
| 2026-12-18 | Support self-hosting, model choice (LiteLLM, etc.), optional masking | Work screens contain sensitive information |
| 2026-12-18 | Recording = video + markers + input/output files, web recorder only | The goal is understanding, not replay. Details in [Recorder](02-recorder.md) |
| 2026-12-18 | Ask right after recording, with a picture, only true unknowns | Memory is fresh and it all happens in one sitting. Details in [Analysis and Questions](03-analysis.md) |

## Open questions

- Through which channel do developers' later questions reach the business user? (Boswell UI, messenger notifications, etc.)
- What file format is the task spec? (Markdown + structured data, etc.)
