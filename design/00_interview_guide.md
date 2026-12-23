# Stakeholder interview

**Held in writing on LINE, 23 December 2026.** Stakeholder: Prof. Loke. The questions were sent at
00:55 and answered at 12:51, with one addition at 14:09. It was a short written exchange, not a
20-minute conversation, so some points stay open. They are listed at the end.

## Questions and answers

The answers are quoted as written.

| # | Question asked | Answer |
|---|---|---|
| 1 | How do you keep track of which run came from which? Do you ever combine two runs into a new one? | "manually, can combine" |
| 2 | After a run has started, do you ever change its parameters? Once it is completed, what should never change? | "no never change" |
| 3 | What do you do with a run that fails or that you give up on? Should the notebook ask for a reason, and would you still branch from it? | "set state to abandon, later can charge back state" (read as: change back) |
| 4 | When you look for an old result or a forgotten plan, what do you usually remember? | "a word, a label, perhaps score" |
| 5 | What would you change or add in the brief, so that you would really use this notebook? | "convenient to run on mobile and desktop" |
| + | Added later | "it would be nice if can link to git it extract from git" |

## What the answers changed

| Assumption | Result | Change |
|---|---|---|
| A1 parameters lock when a run starts | Confirmed (answer 2) | None |
| A2 results lock at completion, notes stay editable | Not contradicted; notes were not discussed | None |
| A3 abandoned runs stay visible and need a reason | Partly: abandoning is a state, but **not a final one** (answer 3). The reason was not discussed | `ABANDONED` can be reopened: INV-5, UC-04, state diagram, `reopen()` |
| A4 branch from any state | Not answered | None |
| A5 more than one parent | Confirmed (answer 1) | None |
| A6 forgotten plans as a list ordered by age | Not answered | None |
| A7 one search bar for text, status and properties | Partly: **labels were missing** (answer 4) | Labels on every run and `label:` in the search: INV-9, UC-01, UC-06 |
| A8 one researcher, one folder, one computer | Changed: **phone and desktop** (answer 5) | Layout for small screens and an option to open the app to the local network: Q-1, Q-2 |
| New | Link to Git (addition) | The current Git commit is stored when a run starts: INV-10, UC-03 |

The design was changed first and tagged `m2b-interview-update`. The code followed.

## Still open

- **Git:** "extract from git" can mean two things. The design reads it as storing the commit that a
  run was made with. It could also mean creating experiments from an existing Git history.
- Is the written reason for abandoning a run wanted, or is it a burden?
- Would he branch from an unfinished or abandoned run (A4)?

## The longer guide prepared before the interview

Five of these ten questions were merged into the ones above, to keep the message short.

| # | Question | Assumption tested |
|---|---|---|
| 1 | Walk me through your last experiment that branched into several variations. How did you record which run came from which? | Background |
| 2 | Have you ever planned a run and then forgotten it? How would you have wanted to be reminded? | A6 |
| 3 | After you start a run, do you ever change its parameters, or do you treat that as a new run? | A1 |
| 4 | After a run is finished, what must stay frozen? What do you still want to edit (notes, results)? | A2 |
| 5 | When you give up on a run, do you want to record why? Should it stay visible? | A3 |
| 6 | Would you branch from a run that is not finished, or that you abandoned? | A4 |
| 7 | Does one experiment ever combine two earlier ones (for example, two winning settings)? | A5 |
| 8 | What do you search for most: a word in your notes, a parameter range, a result threshold, a status? | A7 |
| 9 | Do you open or edit the files outside the app, or keep them in Git? | A8 |
| 10 | What would make you stop using this tool after one week? | Scope |
