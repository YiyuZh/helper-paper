# Finding Papers

Search around the user's research question, rank published work first, and say plainly how sure
each publication status is.

## 1. From research question to directions

Ask for the research question first if it is missing. Then propose 2-4 directions and agree them
with the user before saving to `config.local.json`:

```json
"directions": {
  "证据与引用": {"query": "attribution retrieval augmented generation",
                 "terms": ["attribution", "citation", "grounded", "faithful", "verifiab"]},
  "时效与知识更新": {"query": "outdated knowledge language models",
                   "terms": ["outdated", "temporal", "knowledge update", "knowledge conflict"]}
}
```

- `query`: 3-5 words; arXiv requires all of them, so each extra word narrows the search.
- `terms`: lowercase stems that a relevant title or abstract would contain (`hallucinat` matches
  hallucinate/hallucination). A result needs at least one.
- Avoid one-word queries like "agent" or "education": they return mostly off-topic papers.
- If a direction keeps returning nothing, try another phrasing of the query before widening the time window.

## 2. Run the search

```
python find_papers.py                      # every configured direction
python find_papers.py --direction 证据与引用 --top 5
python find_papers.py --query "legal question answering" --days 60
python find_papers.py --id 2605.23497       # one paper: status, versions, abstract
python find_papers.py --write              # also append to 01_candidates/candidate_intake.md
```

What it does: two arXiv searches per direction (the plain query, and the query restricted to
author comments containing "accepted"), newest first; a tier for each paper from `publication.py`;
accepted papers up to a year old, preprints up to 30 days (`--accepted-days`, `--days`); papers
already in the vault skipped. It ranks by tier, then evidence cues in the abstract, then matched
terms, then date. For a narrow question, run each direction separately and try a second phrasing
before widening the windows; three to five well-chosen papers beat a long list.

## 3. Present the results

Show 3-5 papers, best first. For each: tier label (as the script prints it), English title with a
short Chinese gloss, first-public date, one sentence on why it matters for the question. Close with
the line the script prints: publication status is the authors' own statement on arXiv.

Before you recommend one for close reading, verify its venue: the conference program or
proceedings page, ACL Anthology, OpenReview, DBLP, or the DOI. Only then write 已核验. If you
cannot check, keep 未核验 in the wording.

When only preprints match, say so. Offer a choice: a labelled preprint, older accepted papers
(`--accepted-days 730`), or a well-known earlier paper on the same problem.

## Pitfalls (each one happened)

| Looks like | Actually | How to tell |
| --- | --- | --- |
| "Submitted to ACL 2026" | not accepted | submitted / under review / in submission |
| "ACL Rolling Review ... recommends ... accepted" | a reviewer recommendation | the word recommend |
| "NeurIPS 2026 Workshop on ..." or "... Workshop (NeurIPS 2026)" | workshop, not main conference | workshop anywhere in the sentence |
| "Findings of EMNLP" | accepted, but not the main track | findings |
| "NeurIPS 2026" with no verb | usually the camera-ready, still author-declared | check the proceedings |
| "Extended version of our KDD paper" | the core was published; this version was not reviewed | extended version |
| a famous lab or author | says nothing about this paper's review status | ignore for tiering |
| very close to the topic | relevance, not quality | judge with `quality-card.md` |

## Candidate list format

`--write` appends a dated section to `01_candidates/candidate_intake.md`. When adding by hand, use
the same columns: tier, title, first-public date, direction, link. Remove a paper from the queue
when it is read or rejected, with a one-line reason.
