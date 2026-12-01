# Reviewer Coach (optional)

Use when the user asks for reviewer-style writing lessons, or once they are writing their own
paper. While they are still learning to read, skip it unless asked: one new skill at a time.

## What to give

1-3 points per paper, drawn from that paper, each with:

- a stable id, `WARN-001`, `WARN-002`, ... (reuse an existing id for the same lesson);
- the rule as a short sentence ("A claimed contribution needs evidence in the same paper");
- level: 基础 / 中级 / 深入;
- why a reviewer would object;
- where this paper shows it (paragraph label);
- what the user should do differently in their own writing.

Order of difficulty: first honest claims, precise problem statements and real citations; then
verifiable contributions, baselines and reproducible methods; then experiment design, ablations,
failure analysis and venue fit.

## Memory

- Active lessons: `05_reviewer_coach/reviewer_learning_memory.md` (id, rule, count `n/5`).
- Archive: `05_reviewer_coach/paper_real_learn_for_warn.md`.
- Count +1 only when the user writes or ticks `我注意到了 WARN-XXX`. Your own examples, unticked
  checklists and generated notes do not count.
- At 5/5 move the lesson to the archive and stop teaching it, unless the user's own draft breaks it.
