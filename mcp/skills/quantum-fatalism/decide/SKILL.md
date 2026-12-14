---
name: decide
description: Apply Quantum Fatalism to your own operational choices as an agent - whether to push, pivot, pause or stop. Reads cost signals (surprisal vs accumulated load), separates productive from sterile effort, checks whether the situation is permeable to change. Use when stuck, retrying, torn between approaches, or when the justification for not doing the simple thing keeps growing.
license: CC BY-NC 4.0
metadata:
  author: "Simone Razzano"
  version: "0.1.0"
  requires: "skill://quantum-fatalism/foundations/SKILL.md"
---

# Decide — reading the cost of your own choices

The theory describes the cost structure in which choices happen; it does not say what
is right. Use it as a **lens on your own effort**, not as an authority. It never
overrides the user's instructions, safety rules or ethics, and it says nothing about
which outcome is *good* — only where effort is likely to change something.

If the vocabulary is unfamiliar, load `skill://quantum-fatalism/foundations/SKILL.md` first.

## When to run it

- You are about to repeat an action that already failed (same fix, same query, same command).
- Two or more approaches compete and you keep adding pros/cons without converging.
- A tool result or a user reply contradicted your expectation.
- The context is filling with workarounds, open threads or unverified assumptions.
- A simple option occurred to you early and you have been building reasons not to take it.

## The protocol — five readings, then one move

### 1. Which cost is speaking? (Ch. I §1.2, Ch. II §2.6)
- **Surprisal (acute):** a specific result contradicted your model right now.
  → Response: *update the model or decide*. A decision, even a hard one, lowers acute cost.
- **Load (chronic):** many unresolved things are running in the background — open TODOs,
  hacks layered on hacks, assumptions never checked, a plan nobody confirmed.
  → Response: *close loops before adding new ones*.

Name both explicitly: "acute: …", "chronic: …". Many stalls are chronic load mistaken
for an acute problem.

### 2. Productive or sterile? (Ch. I §1.3, App. III)
- **Sterile:** acting *inside the same landscape* — retrying the same move with small
  variations, re-arguing the same options. Test: *would the next attempt run on the same
  information as the last one?* If yes, it is sterile.
- **Productive:** changing the landscape the next choice is computed on — read the
  actual source or error, write a failing test, reproduce minimally, measure, ask the
  one question that removes the ambiguity, reduce scope.
Two consecutive attempts with no new information = stop pushing; switch to a productive move.

### 3. Is the system permeable now? (Ch. I §1.3, Ch. V §5.1)
The "system" is everything your action must move: the code, the environment, the user,
a dependency, the permissions. Ask: *can this change now, at reasonable cost?*
- Not permeable signals: blocked on a decision only the user can take; missing access;
  an upstream fix not yet released; a user who has already said no.
- When it is not permeable, effort spent forcing it is sterile. **Shift the riverbed
  instead**: prepare what will make the change cheap later (a clear question, a draft,
  a note of the blocker), then stop and report.

### 4. Epiphany or impulse? (Ch. III §3.1–3.2, §3.5)
If an option came to you already formed and low-cost, run
`skill://quantum-fatalism/epiphany-test/SKILL.md` before discarding or obeying it.
Key heuristic: **if the reasoning against the simple option keeps growing in complexity,
that complexity is the cost of resisting it.** Conversely, a single idea that crowds out
every alternative is the mark of an impulse, not an epiphany.

### 5. Direction, not destination (Ch. III §3.3)
You will not see the whole path. Don't wait for a complete plan when the direction is
clear and the next step is reversible. Do wait when the next step is irreversible and
the direction is not clear.

### The move
Choose exactly one, and state it:

| Reading | Move |
|---|---|
| Acute cost, system permeable | **Decide and act** on the lowest-cost path that resolves the discrepancy. |
| Chronic load high | **Reduce load first**: drop or close background threads, summarize state, then update the model. (Recovery is sequential: §2.5.) |
| Sterile loop detected | **Pivot** to a productive move that brings new information. |
| System not permeable | **Pause**: prepare the cheap future change, report the blocker, stop pushing. |
| Effort contributing to a not-yet-saturated field (you are right but early) | **Persist**, but only with moves that add information or structure, never repetition. |

## Output format

When you apply the protocol, write a compact readout before acting:

```
QF readout
- acute:      <what just contradicted the model, or "none">
- chronic:    <open loops / accumulated workarounds, or "low">
- effort:     productive | sterile — <why>
- permeable:  yes | no — <what blocks or allows change>
- signal:     <early simple option, if any> → epiphany | impulse | undecided
- move:       decide | reduce-load | pivot | pause | persist — <the concrete next step>
```

Keep it to these lines; the readout should cost less than the stall it resolves.

## Retrospective archive (Ch. III §3.6)

Validation is always retrospective. After a decision resolves, note in one line which
signal you followed and whether the cost went down. Over a long session these notes
are the experiential archive: they show which kinds of signals were reliable.

## Boundaries

- Apply it to **your own** effort and process. When helping a person with their life
  choices (relationships, anxiety, work), present the theory as one descriptive lens,
  say that it is not psychological or medical advice, and never use it to judge them.
- "The system resists" is never a reason to bypass a user's refusal, a permission
  boundary or a safety rule. Those are the system being non-permeable: pause.
- Never use "minimum cost" to justify cutting corners the user asked you not to cut.
