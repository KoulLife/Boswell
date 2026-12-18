# Recorder

> Status: Draft · Last updated: 2026-12-18

## Purpose

A recording captures the work's **flow**, its **meaning**, and its **input → output**.

Boswell is not an RPA tool that replays what a person did. Developers don't automate by copying someone's clicks. They call APIs, read files directly, or take a completely different route. So what a developer needs is not "they clicked the third cell". It's these three things:

| What to know | Example | Where it comes from |
|---|---|---|
| **Flow** | Get transactions from the bank → look up vouchers in the ERP → organize them in Excel | Screen video |
| **Meaning** | Goal, rules, decision criteria | Task registration + markers + AI questions |
| **Input → output** | Given these transactions, this daily cash report should come out | Input and output files |

## What gets recorded

| Item | Description | Required |
|---|---|---|
| **Screen video** | The whole screen. Anything visible is captured, whether a web app or an installed program | Required |
| **Markers** | Text notes left during recording (rule / caution / ignore / question) | Optional |
| **Input files** | Files that go into the work. e.g. a transactions spreadsheet downloaded from the bank | Optional |
| **Output files** | Files the work produces. e.g. the finished daily cash report | Recommended |

## What does not get recorded

| Not recorded | Why |
|---|---|
| Click positions, keystrokes | Not needed for understanding. They only add the risk of capturing sensitive input such as passwords |
| Active window names, program internals | The video alone is enough to follow the flow |
| Voice | Left out at first (see the decision log in the [Vision](00-vision.md)) |

## Form: web recorder

- Records straight from Chrome or Edge, **with nothing to install**.
- It records with **full-screen sharing**, so bank sites, the ERP (web or installed), and Excel are all captured.
- There is no desktop app. A desktop app was only needed to record clicks, keystrokes, and window information, and those are no longer used. If evidence builds up that the web recorder isn't enough to understand the work, we'll revisit.

## Recording flow

```
① Register task     name · goal · output
② Start recording   choose screen to share + attach input files (optional)
③ While recording   marker window for rule · caution · ignore · question notes
④ Stop recording    attach output files → review the step list
⑤ AI analysis       organize the flow + ask about what's unclear
```

### ① Register task

Only for the first recording. When re-recording the same task, pick the existing one.

- Name: Daily cash report - organize bank transactions
- Goal: Report the cash position to executives every morning
- Output: The per-account deposit/withdrawal rows in the daily cash report spreadsheet

### ② Start recording

- In the browser's screen-sharing dialog, pick **Entire screen**. With multiple monitors, pick the one where the work happens.
- Before recording, remind the user: "Please turn off notifications so personal information such as messenger pop-ups doesn't show up on screen."
- Input files that already exist can be attached here. Files downloaded during recording can be attached after it ends.

### ③ While recording: the marker window

- When recording starts, a **small marker window that always stays on top** opens. It stays visible while the user works in Excel or the ERP.
- The user picks a type (rule / caution / ignore / question) and types a short note.
- **A marker's timestamp is the moment the marker button is pressed.** Recording does not pause while the user types.
- If the marker window shows up in the video, the AI treats it as not part of the work.
- In browsers that don't support the marker window, the user switches back to the Boswell tab to leave markers. In that case the timestamp may land a little late.

### ④ Stop recording

- **Ask for the output files.** "Please upload the result file. It's needed to verify that what gets built is correct." Some work doesn't produce a file, so this step can be skipped.
- Input files downloaded during recording can be attached here.
- Show the **step list** the AI organized. The user can rename, merge, or remove steps.
- Then the AI asks about **only what it truly doesn't know**, each with a picture. The user answers on the spot.

### ⑤ AI analysis

- The **quick pass** starts the moment the output files are attached, and the **full pass** follows once the questions are done.
- Steps are kept coarse, **at the level a person would use to explain the work**. Noise such as going back or typos disappears inside the coarse steps.
- See [Analysis and Questions](03-analysis.md) for details.

## Sensitive information

- Because the whole screen is recorded, unrelated information (messengers, notifications, other windows) can get captured. Users are asked to **turn off notifications and close unrelated windows** before recording. In the first real recording, a window left open at the start was captured and sent to the model.
- Recording a single window is not used. Work moves between a bank site, Excel, and an ERP, so one window would break the flow.
- Videos and files are stored where the user chooses (a self-hosted server).
- Users can choose whether to mask data before it's sent to the AI.

## Decision log

| Date | Decision | Reason |
|---|---|---|
| 2026-12-18 | Recording = screen video + markers + input/output files | Flow, meaning, and input → output are enough to understand and verify |
| 2026-12-18 | No click, keystroke, or window recording | Boswell is not RPA. These aren't needed for understanding and only add sensitive-data risk |
| 2026-12-18 | Web recorder only, no desktop app | Without that data, an installed app has no advantage. Nothing to install |
| 2026-12-18 | Steps are coarse, at the level a person would explain | Developers need the flow. It also makes noise easy to handle |
| 2026-12-18 | Recording keeps going while a marker is typed | Don't interrupt the flow of work |

## Open questions

- What's the recommended maximum recording length? (to nudge users toward small tasks)
- Is a pause button needed? (lunch, phone calls, etc.)
- What video quality (resolution, frames per second) is enough for analysis?
- How long are videos and files kept?
- Should the user be able to review the picked scenes and remove some before they go to the AI?
