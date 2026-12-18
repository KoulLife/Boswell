# Experiment 001: analysis spike

Throwaway code. It answers one question: from a screen recording plus its input and output files, can we get the steps, the rules, and the right questions?

All data is fake: the bank, companies, people, and amounts are made up.

```bash
python make_fixture.py   # fake bank files + a 13-minute fake screen recording (needs Chrome/Edge, ffmpeg)
python make_fixture_expense.py  # a second, different task: corporate-card expense settlement -> fixture_expense/
python analyze.py        # key scenes, file comparison, rules, questions -> out/<fixture>/analysis.md
                         # every script works on ./fixture; set FIXTURE=fixture_expense for the other task
python vision.py         # vision stage on a real model -> out/llm/response.json (needs .env, see .env.example)
                         # then checks the answer against the real scenes (verify.py) and drops what doesn't hold
python questions.py      # merge file + screen questions, rank by impact, apply the cap -> out/questions.md
python test_verify.py && python test_questions.py
```

- `config.yaml`: task registration, scene detection, question cap
- `fixture/ground_truth.json`: the rules used to build the data (answer key; `analyze.py` never reads it)
- `out/llm/prompt.md`: the prompt for the vision-model stage
- `vision_response.json`: that stage done by hand (no API key was available)

Requires Python 3.11+, `pandas`, `openpyxl`, `opencv-python`, `pyyaml`, `pillow`.
