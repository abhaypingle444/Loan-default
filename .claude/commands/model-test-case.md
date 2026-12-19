---
description: Write tests with test-writer, review them with test-reviewer, apply fixes, and report
argument-hint: "[area to test, e.g. preprocessing | api | model | hook | all]"
---

Run the project's test workflow with the two subagents, **one after the other,
never in parallel**. Each step waits for the previous one to finish.

Scope: $ARGUMENTS
(If the scope is empty, use "all": every area in the "What to cover" list of
`.claude/agents/loan-test-writer.md`.)

## Step 1: write

Use the Agent tool with `subagent_type: "test-writer"`. Prompt:

> Write and run pytest tests for this scope: <scope>. Follow your instructions in
> .claude/agents/loan-test-writer.md. Finish with your report: the files added or changed,
> pass/fail/skip counts, the source bugs found, and the gaps.

Wait for the result. Keep its report, and note the agent's ID for Step 3.

## Step 2: review

Use the Agent tool with `subagent_type: "test-reviewer"`. Prompt:

> Review the tests that test-writer just wrote or changed: <file list from the Step 1
> report>. Follow your instructions in .claude/agents/loan-test-reviewer.md and give your
> verdict and your findings.

Wait for the result.

## Step 3: fix (only if needed)

- If the verdict is **approve**, skip to Step 4.
- Otherwise, send the reviewer's `blocker` and `major` findings back to the
  same test-writer agent with SendMessage (its ID from Step 1). If that fails,
  start a new test-writer agent and include the findings and the file list. Ask it
  to fix the tests (not the source code) and rerun the suite.
- Then run test-reviewer **once more** on the same files.
- Stop after this one fix round, even if problems remain. Don't loop.

## Step 4: report to the user

Run `.venv/bin/python -m pytest tests -q` yourself to confirm the final state, then report:

1. The final result: passed / failed / skipped, plus the reviewer's last verdict.
2. The test files added or changed.
3. The reviewer findings that were fixed, and those still open (with severity).
4. **Source code bugs** the tests found (file:line, input, expected vs actual).
   Don't fix them in this command. Ask the user whether they want them fixed.
5. The coverage gaps that remain.

Rules: don't edit source code in this command, don't commit, and never put data
from `bankloans.csv` in tests.
