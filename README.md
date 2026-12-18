<p align="center">
  <img src="assets/banner.svg" alt="Boswell: the life of your workflow, written as it happens" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-2A2118?style=flat-square"></a>
  <img alt="Status: design phase" src="https://img.shields.io/badge/status-design%20phase-7A1F1F?style=flat-square">
  <img alt="Self-hostable" src="https://img.shields.io/badge/self--hostable-yes-3A3027?style=flat-square">
  <img alt="Model-agnostic" src="https://img.shields.io/badge/models-bring%20your%20own-3A3027?style=flat-square">
</p>

<p align="center">
  <b>English</b> · <a href="README.ko.md">한국어</a>
</p>

---

> Your accounting team can't *explain* the daily cash report.
> But they can *show* you.

**Boswell** turns screen recordings of real work into specs that developers can build from.
A business user records a task once. Boswell figures out the steps, the rules, and the data flowing in and out.
When something is unclear, it asks them. When a developer asks *"is this right?"*, Boswell answers and points to the exact moment in the recording.

It's a domain interpreter that sits between the people who do the work and the people who automate it.

## Why

Every AI-transformation project hits the same wall. The work lives in someone's head, and it gets handed over in conversations and documents.

- **Developers don't know the domain.** "Write the daily cash report" says nothing about which numbers come from where.
- **Experts can't put their know-how into words.** A rule like *"only count items marked Completed"* doesn't come up until someone asks.
- **Nobody is around to ask.** The expert is busy, and asking the same thing twice feels awkward.
- **Nobody can verify the result.** Did what you built turn the right input into the right output?

Boswell fixes the handoff rather than the code.

## How it works

<p align="center">
  <img src="assets/how-it-works.svg" alt="How Boswell works: record, interpret, build and verify" width="100%">
</p>

1. **Record.** The business user registers a task (name, goal, output) and records their screen while doing it, right in the browser with nothing to install. Typed **markers** capture the rules as they go: *rule*, *caution*, *ignore*, *question*. The input and output files get attached at the end.
2. **Interpret.** Boswell turns the video into plain-language steps, like *"download yesterday's transactions from the bank"*, not individual clicks. Each recording counts as one case, and differences between cases become branches. Anything ambiguous turns into a question for the expert.
3. **Build & verify.** Developers get a spec they can read, query, and test against.

## What you get

Every task ends up as a **Task Spec**, readable by people and by coding agents alike.

| Part | What's in it |
|---|---|
| **Task spec** | Goal, input → output, steps with video timestamps, rules (each tagged *confirmed*, *observed*, or *inferred*), exceptions, open questions |
| **Verification examples** | Real input/output pairs captured from the recordings. Run them as test cases against what you build |
| **Glossary** | Domain terms explained, so you'll know what a *suspense receipt* is |

The spec works as the spec in spec-driven development: **recording → spec → implementation**.

## Principles

- **Not 100%, but much easier.** AI does 80% of the organizing. People confirm the rest.
- **The original is immutable.** Recordings never change. Only interpretations do.
- **Every answer has evidence.** It points to a timestamp, a marker, or an answer.
- **People outrank guesses.** What the expert wrote beats what the AI inferred.
- **When unsure, ask.** Gaps stay as questions instead of being filled with guesses.
- **Understanding, not replay.** Boswell isn't RPA. It captures the flow, the meaning, and input → output, not clicks.

## Your data stays yours

Work screens are full of account numbers, balances, and customer names. Boswell is built for that from day one.

- **Self-hostable.** Run it on your own servers.
- **Bring your own model.** Connect any OpenAI-compatible endpoint, including gateways like [LiteLLM](https://github.com/BerriAI/litellm) and in-house models.
- **Optional masking.** Mask sensitive data before anything reaches a model.

## Status

Boswell is in the **design phase**. There's nothing to install yet. We're building it spec-first, in public.

- [x] Vision and core concepts
- [x] Recorder design: web-based, nothing to install (video + markers + files)
- [x] Analysis design: key scenes + file comparison, questions right after recording
- [ ] Web recorder
- [ ] Analysis: quick pass and full pass
- [ ] Task spec, verification examples, glossary generation
- [ ] Developer Q&A grounded in recordings
- [ ] Self-hosting, model gateway, masking

## Documentation

| | English | 한국어 |
|---|---|---|
| Vision | [docs/en/00-vision.md](docs/en/00-vision.md) | [docs/ko/00-vision.md](docs/ko/00-vision.md) |
| Core concepts | [docs/en/01-concepts.md](docs/en/01-concepts.md) | [docs/ko/01-concepts.md](docs/ko/01-concepts.md) |
| Recorder | [docs/en/02-recorder.md](docs/en/02-recorder.md) | [docs/ko/02-recorder.md](docs/ko/02-recorder.md) |
| Analysis & questions | [docs/en/03-analysis.md](docs/en/03-analysis.md) | [docs/ko/03-analysis.md](docs/ko/03-analysis.md) |

## Contributing

Boswell is developed **spec-first**. Every feature starts as a document in `docs/` before any code is written, and every decision is recorded along with its reason. Docs are kept in both English and Korean.

The best way to help right now is to read the docs and open an issue. Challenge an assumption, describe a workflow you'd want to record, or ask a question.

## Why "Boswell"?

In the 18th century, James Boswell followed Samuel Johnson around for years, writing down what he said and did. The result, *The Life of Samuel Johnson*, is still called one of the greatest biographies in English.

Boswell does the same for your work. It watches closely, writes everything down, and asks when it doesn't understand.

## License

[Apache License 2.0](LICENSE)
