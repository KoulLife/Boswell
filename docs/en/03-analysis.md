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

1. **When the screen changes**: not only switching windows or pages, but also **local changes**. The screen is split into small blocks and the **block that changed most** is used, not the average over the whole screen. A whole-screen average misses a filter menu opening or one column being filled in.
2. **When a marker was left**: a moment the user flagged as important
3. **The end of a stay**: small changes add up while a screen stays put for a long time (2 minutes by default), so **the end state is taken too**. For stays over 10 seconds, the start and end are compared, and the end state is kept if small changes have added up. Typing into cells on a large screen is too small to count as a scene change. Frames right at a cut can mix two screens, so the frame 1 second before the change is used.

When the screen changes several times within a second (window animations), only the last, settled scene is kept. The video is read at 2 frames a second. Real recordings are 30 fps at 4K, and keeping every frame at full size runs out of memory.

Each scene records **how long the user stayed on it**. Long stays usually mean slow manual work, which points to where automation pays off most. (Experiment: entering transaction categories took 5:19 of a 13-minute recording.)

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

Patterns file comparison finds (confirmed in experiments):

| Pattern | Example |
|---|---|
| **Copied as is** | bank "Withdrawal" → report "Withdrawal" (including format changes such as keeping only the date) |
| **Filter by value** | only rows with status "Completed" |
| **Filter by text** | rows whose memo contains "personal" are left out |
| **Keyword category** | memo contains "payroll" → category = Payroll |
| **List category** | Hanbit, Daon, Mirae → Sales deposit (whether the list is fixed is asked) |
| **Leftover category** | deposits matching nothing above → Unidentified (the rule is asked) |
| **Lookup in another file** | account code looked up from the code table by expense type |
| **Cap or transform** | meals: min(amount, 30,000); everything else as is |
| **Appended rows** | existing rows kept as is, 4 new expenses added below (where they came from is asked) |
| **Summary** | count per employee, sums per account |
| **Formula** | closing balance = opening balance + deposits - withdrawals |

Principles:
- **Judge by structure.** A number like "summary tables have 5 rows or fewer" breaks on the next task. The detail table is the biggest table that reuses the most input columns; the others are summaries.
- **Match rows only on columns copied as is.** Matching on a column with some changed values miscounts the dropped rows. Changed columns get their own search for a transform rule.
- **Never skip an unknown pattern silently.** Report it as "mostly the same, but N rows differ" and make it a question candidate. Real work keeps producing patterns not in the table above.
- **Matching a marker means Confirmed.** When a marker's words ("Completed") or numbers ("30k" = 30,000) match a rule, its source is raised to Confirmed.

## ④ Synthesize

Combine observations, file comparison, and markers into **coarse steps**, **rules**, and **data flow**. Everything gets a source.

| Source | Meaning | Example |
|---|---|---|
| **Confirmed** | The user said it directly, in a marker or an answer | "Completed only" (marker at 03:12) |
| **Observed** | It appears as fact in the video or files | 8 rows were dropped, all Pending |
| **Inferred** | The AI's guess. A hypothesis until confirmed | Looks like a daily task |

**Claims without evidence (a video timestamp or a file) are discarded.**

### Verification: checking model answers against the real scenes

"Claims without evidence are discarded" is not left to the prompt. **Code checks it.** As soon as a model answer arrives:

| Check | If it fails |
|---|---|
| Does each timestamp (scenes, step evidence, noise, questions) match a real key scene? | Dropped. If only part of a step's evidence is wrong, only that part is removed |
| Do durations in the text ("5 min 19 s") match the real stay time (±2 s, including sums of back-to-back scenes)? | Only the time claim is dropped; the step stays |
| Is a scene both noise and evidence for a step? | Dropped (contradiction) |

Dropped items are kept with their reasons. Verification also shows **whether what we gave the model was right**. In the experiment, the first error the checker caught was not a model hallucination but our own code miscalculating a scene's stay time. The model had repeated the wrong number from the prompt.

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

Question candidates come from two places: file comparison (list categories, reasons for filters, unknown transforms) and screen observation (schedule and scope, handling mismatches, delivering the result, input source). The model gets those four as a checklist for screen questions.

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

### Priority and limit

The number of questions asked at once is capped, and the cap can be changed in the config file (see [Configuration](#configuration)).

**Code sets the order, not the model.** Asked whether a question is blocking, the model says yes to almost everything. So the model only gives each question's **kind** (what its answer affects), and scores come from fixed rules.

1. **Same-shape questions are merged.** "Is there a fixed list for sales deposits?" and "...for vendor payments?" become one question.
2. **Scored by impact.** Scope and schedule > exceptions > data rules > delivery > input source. Data rules get extra points by **the share of result rows they affect**.
3. **A screen question on the same topic as a file question is deferred.** The file question has real rows behind it, so it is more specific. Data-rule questions are not merged with each other, and neither are screen questions: the same kind can still ask different things.
4. **Ask up to the cap.** The rest stay in the spec as Inferred.

The scoring weights can also be changed in the config file. Every organization has its own idea of what to ask first.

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
  scenes:
    change_threshold: 12   # block-level change above this starts a new scene
    long_dwell_seconds: 120  # stays longer than this also keep their end state
  questions:
    max_per_session: 5     # max questions asked right after a recording (default 5)
    priority:              # score per question kind (higher is asked first)
      scope: 100           # scope and schedule
      exception: 60        # handling exceptions
      data_rule: 50        # data rules (+ share of rows affected × 50)
      output_delivery: 30  # delivering the result
      input_source: 20     # input source
  quick:
    timeout_minutes: 5     # past this, the quick pass notifies the user later
```

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| **Hallucination**: claiming to see what isn't on screen | Evidence required for every claim; code checks it against the real scenes and drops what fails. Observation and interpretation are separate stages |
| **Errors in our own pipeline**: giving the model wrong input | Verification results tell model errors from input errors. When the model is wrong, check the prompt first |
| **Rules fitted to one task**: breaking on the next | Judge by structure, not number assumptions. Run each new task unchanged first, then fix what breaks in a general way |
| **Results vary between runs**: 8 steps one time, 9 the next | Code decides where determinism matters, like question order. The user reviews the step list right after recording |
| **The "why" isn't on screen** | Don't try to solve it with analysis. Ask. Question quality is service quality |
| **Misreading the screen**: small text, dense tables | Trust files over video for text and numbers. In a real recording the model read "subway" as "dentist"; file comparison had it right |
| **Unrelated screens reach the model** | Ask users to close unrelated windows before recording. Consider letting the user review and remove scenes before they are sent ([Recorder](02-recorder.md)) |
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
| 2026-12-18 | Scene changes by the most-changed block; long stays also keep their end state | A whole-screen average missed local changes like menus and filled-in columns (experiment) |
| 2026-12-18 | Record each scene's stay time and keep it in the spec | Long stays are where automation pays off most |
| 2026-12-18 | Add a verification step that checks model answers against the real scenes in code | Prompt instructions alone can't stop unsupported claims. It also caught a bug in our code (experiment) |
| 2026-12-18 | On a wrong duration, keep the step and drop only the time claim | A correct step was once thrown out over one duration (experiment) |
| 2026-12-18 | Code sets question order by impact; the weights live in the config file | The model calls almost every question blocking. The order must not shift between runs |
| 2026-12-18 | File comparison judges by structure; unknown patterns become questions | Assumptions fitted to the daily cash report broke in five places on expense settlement (experiment) |
| 2026-12-18 | Read video at 2 frames a second; re-read full frames only for picked scenes | A real recording (30 fps, 4K) can't keep every frame in memory (real recording) |
| 2026-12-18 | Several changes within a second keep only the last scene; stays over 10 s keep their end state if changes added up | A window animation was picked twice, and 35 seconds of typing into cells were invisible (real recording) |
| 2026-12-18 | Defer a screen question on the same topic as a file question | The same thing was asked twice (real recording) |

## What the experiments showed

The pipeline was run on two tasks built from fake data: a daily cash report and an expense settlement. The code is in `experiments/001-analysis-spike/`.

| | Daily cash report | Expense settlement |
|---|---|---|
| Recording | 13 min, 15 screens, 1 marker | 11 min, 14 screens, 1 marker |
| File comparison (no AI) | 15 of 16 planted rules | All planted file rules |
| Screen observation (internal model) | 8–9 steps, noise screen separated | 7 steps, through approval submission |
| Time | 16 scenes, about 30 s | 15 scenes, about 30 s |

What we learned:
- **The model generalizes well at understanding screens.** A prompt tuned on the daily cash report worked unchanged on expense settlement.
- **File comparison meets new patterns with every task.** That is why passing unknown patterns on as questions matters.
- **Limit**: both tasks are fake data built knowing the answers, so they are cleaner than real work. They must be checked against real (masked) work.

### First real recording

A person recorded it by hand with the Windows Snipping Tool: 44 seconds at 4K, adding 4 new expenses to a fake card statement and saving it.

- **The task was understood.** 3 steps (review → enter → save) and 3 questions (schedule, where the result is kept, where the new expenses came from), with realistic suggested answers.
- **Five problems fake data never showed**: appended rows weren't understood, memory ran out, a window animation was picked twice, typing into cells was invisible, and the same topic was asked twice. All were fixed in a general way, and the two fake tasks gave the same results as before.
- **Not fixed**: the model misreading text (handled by trusting files), and an unrelated window (this conversation) being captured at the start and sent to the model.
- The model call took 153 seconds for 5 images, against about 30 seconds for 16 before. The cause is not known yet.

## Open questions

- What's the target time and default timeout for the quick pass? (Experiment: about 30 s per model call for 15–16 scenes)
- Do the file comparison patterns hold on real work data? How do we grow the set of common patterns?
- Should unknown transform patterns go to the model, or only become questions?
- For scenes with a lot of typing in a short time, is the end state enough?
- How are non-Excel/CSV files (PDF, images) compared?
- How is work that doesn't produce a file verified?
- Through which channel do developers' later questions reach the business user?
- Should "Not sure / someone else should check" answers be forwardable to another person?
