# Analysis and Questions

> Status: Draft · Last updated: 2026-12-18

## Purpose

Turn a recording (video + markers + input/output files) into a task spec. What the video alone can't show, especially the **"why"**, gets asked of the business user right after recording, with a picture.

Two principles drive everything here:

- **Never mix what was seen with what was guessed.** Everything carries a source.
- **Ask only what is truly unknown.** Too many questions, and business users stop using Boswell.

## Overall flow

```
Input: task registration · video · markers · input/output files
   │
① Preprocess      video → key scene images / files → tables / masking
② Observe         per scene: which program, which screen, what changed
③ Compare files   what changed between the input and output files, and how
④ Synthesize      observations + file comparison + markers → steps, rules, data flow
⑤ Ask             ask the business user about the unknowns right after recording
⑥ Apply answers   update the spec; if new gaps appear, back to ⑤
```

## Quick pass and full pass

To ask right after recording, analysis has to be fast. So it runs in two passes.

| | Quick pass | Full pass |
|---|---|---|
| When | Right after recording, while the user waits | After the questions, in the background |
| Goal | Draft steps and questions | The complete task spec |
| Scope | Coarse scene observation, file comparison, candidate questions | Every scene, data flow, verification examples, glossary |
| Result | Step list, questions | Task spec |

The quick pass runs in the background while the user attaches the output files and reviews the step list.

## ① Preprocess

### Video → key scenes

The whole video is never sent to the AI. Only some models accept video, which clashes with the model-choice principle, and it's expensive. Instead, **only key scenes are extracted as images**, which almost every model can read.

Scenes are picked by three criteria:

1. **When the screen changes significantly**: switching windows, moving to another page
2. **When a marker was left**: a moment the user flagged as important
3. **Screens that stay put**: if nothing changes, one image is enough

### Files → tables

Excel and CSV files are read as sheets, column names, and rows. Numbers are read from files, never from the video.

### Masking

When masking is on, sensitive information (account numbers, etc.) is hidden in scene images and files before anything reaches the AI.

## ② Observe

For each scene, record **only what was seen**. No guessing at "why" at this stage. Once observation and interpretation get mixed, the AI starts producing convincing fiction.

```
03:12  Excel | daily-cash-report.xlsx | sheet "December"
       Change: pasted 8 amounts into column D, deleted 3 rows
```

## ③ Compare files

The video shows what was done. The files show exactly **how the data changed**. Even when the user leaves no marker, the data reveals the rules.

```
Input:  50 bank transactions
Output: 42 deposits in the daily cash report
Diff:   all 8 missing rows have status "Pending"
 → Candidate rule: "Only Completed items are included" (inferred, to be asked)
```

What file comparison finds:
- **Filters**: which rows were dropped, and what do they have in common?
- **Mappings**: which input column went to which output column? (bank "Withdrawal" → report column E)
- **Calculations**: sums, classifications, transformations

## ④ Synthesize

Combine observations, file comparison, and markers into **coarse steps**, **rules**, and **data flow**. Everything gets a source.

| Source | Meaning | Example |
|---|---|---|
| **Confirmed** | The user said it directly, in a marker or an answer | "Completed only" (marker at 03:12) |
| **Observed** | It appears as fact in the video or files | 8 rows were dropped, all Pending |
| **Inferred** | The AI's guess. A hypothesis until confirmed | Looks like a daily task |

**Claims without evidence (a video timestamp or a file) are discarded.**

## ⑤ Ask: right after recording, with a picture

### Flow

```
Recording stops
  ├─ Attach output files     ← quick pass starts
  ├─ Review the step list    ← fix or merge coarse steps
  ├─ Answer questions        ← only true unknowns, picture + suggested answers
  └─ Done                    ← full pass starts
```

Why ask right after recording:
- Memory is fresh, so answers come easily.
- No separate channel is needed to deliver questions.
- Recording through answering happens in one sitting.

### What to ask

| Ask | Don't ask |
|---|---|
| Anything whose answer **changes the automation's result** (rules, conditions, exceptions) | Anything already visible on screen or in the files |
| **Data changes** that may be mistakes or intentional (deleted rows, edited values) | Noise such as going back or typos |
| Cases where markers and actual actions disagree | Details that don't affect the result |

There are two kinds of questions:
- **Blocking**: the spec can't be written without the answer. Asked first.
- **Supplementary**: nice to have. Asked only if there's room under the limit.

Inferences that weren't asked about stay in the spec as **Inferred**. Developers can ask about them later if needed.

### Question format

```
┌──────────────────────────────────────────┐
│ [Screenshot at 03:12, relevant area boxed] │
│                                          │
│ You left out 8 "Pending" rows. Why?       │
│   ○ Only Completed items go in the report │
│   ○ Just an exception this time           │
│   ○ Not sure / someone else should check  │
│   ○ Type an answer: ________              │
└──────────────────────────────────────────┘
```

- **Picture**: not the whole screen. The relevant area is boxed.
- **Suggested answers**: the AI offers likely answers so most questions take one click.
- **"Not sure"**: the user may not know either. That answer stays in the spec as an open question.

### Question limit

The number of questions asked at once is capped, and the cap can be changed in the config file (see [Configuration](#configuration)). If there are more blocking questions than the cap allows, the most important ones are asked first and the rest wait for the next recording or a later time.

## ⑥ Apply answers

- When an answer arrives, the item changes from **Inferred → Confirmed**.
- If an answer opens a new gap, go back to ⑤.
- **When no blocking questions remain**, the spec is considered complete.

## When analysis runs long

For long recordings, even the quick pass can take a while. If it doesn't finish within the set time, the user sees "We'll let you know when the analysis is done", and comes back later through a link to answer.

## Configuration

Behavior settings go in a config file. Secrets (API keys, etc.) go in `.env`. The config file's name and format will be decided during implementation.

```yaml
# Example
analysis:
  questions:
    max_per_session: 5     # max questions asked right after a recording (default 5)
  quick:
    timeout_minutes: 5     # past this, the quick pass notifies the user later
```

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| **Hallucination**: claiming to see what isn't on screen | Evidence required for every claim; claims without evidence are discarded. Observation and interpretation are separate stages |
| **The "why" isn't on screen** | Don't try to solve it with analysis. Ask. Question quality is service quality |
| **Misreading the screen**: small text, dense tables | Trust files over video for numbers |
| **Question fatigue** | Only true unknowns, a cap, suggested answers |

## Decision log

| Date | Decision | Reason |
|---|---|---|
| 2026-12-18 | Analyze key scene images instead of the whole video | Fits the model-choice principle; cheaper and easier to control |
| 2026-12-18 | Three sources: Confirmed / Observed / Inferred | Facts and guesses stay apart. Inferred items become question candidates |
| 2026-12-18 | File comparison is a core source of evidence | Data is more accurate than video for numbers and rules |
| 2026-12-18 | Ask right after recording, with a picture, only true unknowns | Memory is fresh, and it all happens in one sitting with no extra channel |
| 2026-12-18 | The question cap is set in the config file | Every organization tolerates a different number of questions |
| 2026-12-18 | Split analysis into a quick pass and a full pass | Asking right after recording requires a short wait |

## Open questions

- What's the target time and default timeout for the quick pass?
- How are non-Excel/CSV files (PDF, images) compared?
- How is work that doesn't produce a file verified?
- Through which channel do developers' later questions reach the business user?
- Should "Not sure / someone else should check" answers be forwardable to another person?
