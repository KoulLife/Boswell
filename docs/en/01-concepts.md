# Core Concepts

> Status: Draft · Last updated: 2026-12-18

This document defines Boswell's core concepts and how they relate. Other documents use these terms.

## At a glance

```
Task
 ├─ Recording #1 ─┬─ Screen video
 │                ├─ Markers
 │                └─ Input/output files
 ├─ Recording #2
 ├─ Recording #3  (replaces #1 → #1 is excluded from the spec)
 ├─ Questions
 └─ Spec v3  ← combines recordings, markers, and answers
     ├─ Task spec
     ├─ Verification examples
     └─ Glossary
```

## Task

A unit of work someone wants to automate. The business user registers it before recording.

- **Name**: e.g. Daily cash report - organize bank transactions
- **Goal**: why this work is done. e.g. Report the cash position to executives every morning
- **Output**: what exists when the work is done. e.g. The per-account deposit/withdrawal rows in the daily cash report spreadsheet

We recommend splitting large tasks (writing the whole daily cash report) into smaller ones. The smaller the task, the more accurately the AI understands it.

## Recording

A record of one run of a task. **One recording = one case.**

A recording is made of a **screen video + markers + input/output files**. Click positions and keystrokes are not recorded. See [Recorder](02-recorder.md) for details.

- The original is never modified.
- The same task can be recorded many times. Recording on a different kind of day (e.g. a day with a foreign-currency deposit) brings out exception cases.
- A bad take is not deleted. It is marked **"Replaced"**, and replaced recordings are not reflected in the spec.

## Marker

A **text note** the business user leaves at a specific moment by pressing a hotkey during recording. Since there is no spoken narration, markers are the main way to explain the "why".

| Type | Purpose | Example |
|---|---|---|
| **Rule** | A decision rule | Only process items whose status is Completed |
| **Caution** | An easy place to make mistakes | Always change the date filter to the previous day |
| **Ignore** | An action that isn't part of the work | A screen opened just to check something |
| **Question** | Something the user isn't sure about either | Ask the team lead about on-hold items |

Rules left as markers get the source **Confirmed** and take priority over AI guesses.

## Question

Something the AI can't decide from the recordings alone. Questions come up when:

- The reason for an action is unclear: "Why did you skip this row at 03:12?"
- It's unclear whether something was a mistake or on purpose: "You downloaded the transactions twice. Were the date ranges different?"
- Recordings disagree: "You did A in #1 and B in #2. What decides which one?"
- A developer asks something the AI can't answer

Most questions are asked **right after recording**, on the spot, with a picture of the scene and answers suggested by the AI. Only things that change the automation's result are asked, and the number asked at once is capped. See [Analysis and Questions](03-analysis.md) for details.

When the business user answers, the answer goes into the spec and stays there as evidence.

## Source

Everything in a spec carries a source.

| Source | Meaning |
|---|---|
| **Confirmed** | The user said it directly, in a marker or an answer |
| **Observed** | It appears as fact in the video or files |
| **Inferred** | The AI's guess. A hypothesis until confirmed, and a question candidate |

## Spec

The result of combining all of a task's recordings, markers, and answers. Its version goes up whenever a recording or answer is added.

**1. Task spec**
- Goal, input → output
- Steps: the work in order, at the level a person would use to explain it. e.g. Download the previous day's transactions from the bank site. Each step points to a moment in the video as evidence.
- Rules: decision rules, each labeled with its source (Confirmed / Observed / Inferred).
- Exceptions and branches: cases that differ between recordings. e.g. When the account is in a foreign currency
- Open questions

**2. Verification examples**
- Pairs of input files and output files attached to the recordings
- Developers use them as test cases to verify what they build.

**3. Glossary**
- Domain terms used in the task. e.g. Suspense receipt: an account that temporarily holds a deposit whose source is unknown

## Original and steps

Boswell splits a recording into two layers.

| Layer | Content | Editable |
|---|---|---|
| **Original** | Screen video, markers, input/output files | No |
| **Steps** | The coarse flow the AI pulled out of the video | Yes |

- Steps are not click-level. They're **at the level a person would use to explain the work**. Noise such as going back or typos disappears inside the coarse steps.
- But actions that look like business decisions are never skipped silently. The AI asks about them. (e.g. a few rows were deleted in Excel → "Why did you delete these rows?")
- After recording, the business user can skim the step list and rename, merge, or remove steps.
