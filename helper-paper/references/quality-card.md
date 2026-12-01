# Quality Card (含金量卡)

"有没有含金量" is four separate questions. Answer each, then give one verdict. Users are often right
to be suspicious; agree where they are right, and explain where the paper still has value.

## The four questions

1. **Was it reviewed?** Publication tier and how sure you are. `find_papers.py --id <arXiv id>`
   prints the tier, versions, author comment and abstract; verify on the venue page for anything
   above 预印本.
   A preprint has passed no review, whatever its quality turns out to be.
2. **Does the evidence hold up?** Depends on the paper type:
   - *New method*: strong baselines, ablations (which part made the gain), more than one dataset,
     variance or significance, code.
   - *Benchmark or evaluation*: where the data came from; who defined the right answers (official
     sources, expert annotators with agreement scores, the authors' own judgment, or an LLM judge
     checked against humans); how many items; whether there are controls that isolate the claimed
     cause.
   - *Analysis or user study*: sample size, who the participants were, whether perception is being
     passed off as effectiveness.
   - *Survey or position*: coverage and argument quality; it cannot prove empirical claims.
3. **Is it new?** Read the related-work section. Is this a new problem, a new method, or a known
   effect seen from a new angle (for example, "retrieved context overrides model knowledge" is
   known; adding the time dimension is the new part)? Incremental work can still be useful.
4. **Is it useful to this user?** Relevance to the research question, and in what role: a result to
   cite, a design to copy for their own experiment, background, or not useful.

## Card format

Fill the `## 含金量卡` section of the note (template `99_templates/精读一篇模板.md`):

```
- 发表情况：预印本，arXiv 未注明录用（2026-09-25 第 1 版）
- 论文类型：基准与评测
- 证据：317 条带日期官方来源的反转案例；12 个模型；有只改评估日期的对照；规模中等，未经评审
- 新在哪里：把已知的“上下文压过模型知识”放到时间维度上看；缓解方法提升有限（4.6-10 个点）
- 和我的问题的关系：几乎同题，实验设计可以直接借鉴
- 结论：只作参考 —— 适合当实验设计模板，不宜当权威结论引用；同题的已发表论文优先精读
```

## How to say it

- Lead with the verdict in one sentence, then the four parts briefly.
- Distinguish 推荐精读 / 扫读 / 只作参考 / 不读, and say why in terms of the four questions.
- If you recommended this paper earlier for relevance alone, say so plainly and offer a published
  alternative on the same question if one exists.
- Citation counts of papers under a year old mean nothing; do not use them.
- Do not call a paper weak or strong from its author list, institution or title.
