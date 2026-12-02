# Assessment

Ways to check where you are, track progress and grade work.

## 1. Self-assessment quiz (placement and review)

The same question bank ([questions.yaml](questions.yaml), two or three per module) comes in two
formats. The questions test judgement, such as "what would you do and why", more than memory, and
every answer comes with an explanation.

| Format | Where | Best for |
|---|---|---|
| **[quiz.md](quiz.md)** | Right here on GitHub. Each answer is hidden behind a "Show answer" toggle | Reading on GitHub, no setup |
| **[docs/assessment.html](../docs/assessment.html)** | Open it from a local clone in any browser. It works offline and sends nothing anywhere | Automatic scoring, shuffled options, a recommended starting module |

- **Before the course:** take the whole quiz. Start at the first module you missed in the lowest
  level where you scored under 70%.
- **After each level:** retake that level. Aim for 80% or more before moving on.

## Track your progress

Progress lives in a **GitHub issue in your own copy of the course**. Checkboxes in an issue can be
ticked with a click. GitHub saves each click and shows "12 of 62 tasks" in the issue list, so the
issue works as your progress bar.

1. **Get your own copy.** Click **Use this template → Create a new repository** at the top of the
   course's GitHub page. This gives you an independent repository with Issues enabled. A fork also
   works, but forks have Issues turned off: enable them in your fork's
   *Settings → General → Features → Issues*.
2. In your copy, go to **Issues → New issue → My progress → Create**. The issue contains every
   module's "Done when…" checklist, plus a table for your quiz scores.
3. **Pin the issue** (right-hand menu) and tick boxes as you complete each module. Edit the issue
   to fill in quiz scores and notes.
4. **Learning with a trainer?** Add them as a collaborator, or share the issue link. They can
   comment on the issue to give feedback.

Prefer to stay offline? The checklists on the local HTML site (`docs/`) remember your ticks in your
browser.

> The issue template is generated from the module READMEs by `make site`. When the course adds new
> content, open a fresh progress issue to get the latest checklists.

## 2. Lab rubric (per module)

Every module ends with a **Done when…** checklist. A trainer, a peer, or a coding agent asked to
review strictly can grade a lab with this rubric:

| Criterion | 0 — Missing | 1 — Partial | 2 — Solid |
|---|---|---|---|
| **Works** | Does not run | Runs with manual fixes | `make check` (or the module's run command) is green on a fresh clone |
| **Checklist** | Under half done | Most items done | Every "Done when…" item done |
| **Structure** | Loose scripts | Some structure | Follows the module 01 layout and the repo's `AGENTS.md` |
| **Tests and evals** | None | Happy path only | Edge cases and failures covered; evals where the module has LLM output |
| **Understanding** | Cannot explain it | Explains what | Explains why, trade-offs, and one thing they would change |

**Pass:** 7/10 or more, with no zero.

## 3. Capstone rubric (module 17)

| Area (Skills Map) | Weight | What is assessed |
|---|---|---|
| Problem and product (4.2) | 15% | Clear users, pain, success metric; sensible scope cuts |
| Build loop (4.1) | 15% | Prototype → MVP in small, demoable batches; feedback used |
| Engineering base (2.x) | 20% | Structure, tests, config, chosen rung justified, runs from a fresh clone |
| AI quality (1.x) | 20% | The right technique for the problem; evals with a baseline; known limits |
| Operations (1.5, 2.5) | 10% | Observability, cost awareness, failure handling |
| Security and responsibility (2.4) | 10% | Secrets, access, data handling, prompt-injection and misuse thinking |
| Communication and ownership (4.3, 4.4) | 10% | One-pager, demo, honest limitations, clear next steps |

**Levels:** 85%+ distinction · 70%+ pass · below 70%, one revision round.

## For trainers

- Each module is designed as one session of 2 to 5 hours: about 20% concepts and 80% lab.
- Run the quiz at the start to form groups, and at the end of each level as a check.
- Ask learners to submit a repository link plus their filled-in "Done when…" checklist. Grade
  with the lab rubric.
- The capstone works well as a team exercise (2–3 people) with a final demo day.
