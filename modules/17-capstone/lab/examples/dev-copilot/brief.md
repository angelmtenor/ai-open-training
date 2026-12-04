# Dev Copilot: one-page brief

## Problem

Reviewers at Acme Cloud read every pull request with the same care, about 40 a week per team.
Around one commit in four needs a fix within a month, and those fixes cost a reviewer, the author
and sometimes a customer an afternoon each. Nobody knows which changes deserve the extra look.

## Users

The two senior reviewers of the Insights team first. Sam (tech lead) agreed to try it for two weeks.

## Decision supported

"Which of today's changes should I review most carefully, and what should I look at in them?"

## Success metric

Reading the top 25% of commits that the Copilot flags finds at least 50% of the commits that later
needed a fix (recall at 25%), on the last 30% of history, against 40% for the size rule.

## Scope

**In (MVP):**

- A risk score and its top three reasons for each commit, from git history only
- A two-line summary of each diff, from an LLM
- A short list in the morning: the day's riskiest changes

**Out (not now):**

- Comments on the pull request (a script first; integration if reviewers ask for it)
- Code ownership, CI results, issue trackers
- Any automatic blocking of merges

## Approach

LightGBM on commit features (size, file history, past fixes, author experience), tuned with Optuna,
explained with SHAP, as in module 04. The baseline is the rule "flag the biggest 25% of commits".
An LLM only summarises the diff; it never scores. Labels come from later fix commits (SZZ-like),
checked by hand on 30 commits.

## Rung

Scripts (rung 1) for the first two weeks, because the users are two people, the data is a git
clone and the output is a daily list. Not services: there is no second client yet. Local services
come when a review tool needs to call it.

## Risks

- Noisy labels: a "fix" message may not fix the commit we blame. Check 30 by hand; measure noise
- Leakage: features must use only history before the commit. A test checks it on a tiny repo
- People: a score next to a name can feel like blame. Show reasons, not rankings of authors
- Code sent to an LLM: only diffs of this repo, and only with an approved provider
- Nobody looks at it: one list, in the morning, in the channel they already read

## Cost

Training is local and free. Summaries: about 40 diffs a day × 2,000 tokens ≈ 2.4M tokens a month,
under 10 € a month for the team with a small model. About 5 € per reviewer per month.

## Plan

1. Week 1: dataset and baseline from our own repo; 30 labels checked by hand
2. Week 2: LightGBM + SHAP beats the baseline on the last 30% of history; eval report
3. Week 3: the morning list with reasons and LLM summaries, shown to Sam daily
4. Week 4: what Sam changed in their reviews; decide on services or stop
