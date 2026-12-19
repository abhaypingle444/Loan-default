---
description: Run loan-code-quality-reviewer and loan-security-reviewer in parallel and merge their findings
argument-hint: "[files or area to review; empty = changed files, or the whole project if nothing changed]"
---

Review the project with the two reviewer subagents **running in parallel**.

Scope: $ARGUMENTS
(If the scope is empty, each reviewer uses its default: the changed files, or the
whole project when the working tree is clean.)

## Step 1: run both reviewers at the same time

In a **single message**, make two Agent tool calls so they run in parallel:

1. `subagent_type: "loan-code-quality-reviewer"`, prompt:
   > Review code quality and ML correctness for this scope: <scope>. Follow
   > .claude/agents/loan-code-quality-reviewer.md and give your full report.
2. `subagent_type: "loan-security-reviewer"`, prompt:
   > Review security and data privacy for this scope: <scope>. Follow
   > .claude/agents/loan-security-reviewer.md and give your full report.

Wait for both to finish. If one fails, report the other's result and say which one failed.

## Step 2: merge into one report

Don't paste the two reports one after the other. Combine them:

1. **Verdict**: one line each. Code quality: good / minor issues / needs changes.
   Security: risk level, plus whether it's OK to deploy publicly.
2. **Fix first**: every critical/high security finding and every high
   code-quality finding, in one list ranked by impact. Give each one: severity,
   `path:line`, the problem, the fix, and its source (quality or security).
3. **Should fix**: the medium findings, grouped by file.
4. **Nice to have**: the low/info findings and hardening ideas, briefly.
5. **Overlaps**: where both reviewers flagged the same thing, list it once and
   note that both found it. If they disagree, state both views.
6. **What's good**: 2–4 bullets.

Check before you include a finding: open the cited line and confirm it says what
the reviewer claims. Drop findings you can't confirm, and say how many you dropped.

## Step 3: stop

Don't fix anything, don't commit, don't deploy. End by asking the user which
findings they want fixed.
