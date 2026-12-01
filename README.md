# Helper Paper

一个给 Codex 和 Claude Code 用的论文阅读 skill，适合刚开始读英文论文的人。它做四件事：

- **围绕你的研究问题找论文，已发表的优先。** 按 arXiv 上作者注明的录用情况，把论文分成顶会/顶刊、其他已录用、研讨会、预印本四档。预印本只在没有已发表论文时补位，并且明确标出“未经评审”。
- **判断一篇论文值不值得读。** 从四个方面讲清楚“含金量”：是否经过评审、证据是否站得住、新在哪里、对你有什么用。
- **一段一段带你读。** 每段原文都有编号（例如 `[p3¶2]`），讲解和翻译都指回原文位置。需要时给中英对照：英文原文保持原样，下面是中文。
- **检查你写下的理解。** 读完一小块，你用自己的话写两三句，AI 指出哪里对、哪里偏了，并附原文依据。只有你自己写过理解，才算读完。

不需要任何 API key，也不需要另外安装翻译工具。

## 三分钟上手

1. 安装（Windows PowerShell）：

   ```powershell
   git clone https://github.com/YiyuZh/helper-paper.git
   cd helper-paper
   powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
   ```

   默认装到 `~/.codex/skills` 和 `~/.claude/skills`。只装一个就加 `-Target codex` 或 `-Target claude`。macOS / Linux 用 `./install.sh`。重装时旧版本移到 `~/.helper-paper-backups/`，不留在 skills 目录里，免得被当成第二个 skill 加载；你的 `config.local.json` 会被保留。

2. 写下你的研究问题：把安装目录里的 `config.example.json` 复制成 `config.local.json`，填写 `research_question`（一两句话）。`directions` 可以先不填，第一次找论文时 AI 会和你一起定。

3. 准备论文库（Obsidian vault 里的 `paper` 文件夹）：

   ```powershell
   python "$env:USERPROFILE\.claude\skills\helper-paper\scripts\init_paper_vault.py" --root "D:\Obsidian\MyVault\paper"
   [Environment]::SetEnvironmentVariable("HELPER_PAPER_VAULT_ROOT", "D:\Obsidian\MyVault\paper", "User")
   ```

   已经有论文库的话，只设置 `HELPER_PAPER_VAULT_ROOT` 即可。不会改动你原有的文件。

4. 在 Codex 或 Claude Code 里说：`start my day` 或 `今天读哪篇`。

PDF 取文字需要以下任意一个：`python -m pip install pymupdf`，或者 pypdf、pdfplumber、Poppler 的 `pdftotext`。

## 平时这样说

| 你想做什么 | 这样说 |
| --- | --- |
| 开始今天的阅读 | `start my day` / `今天读哪篇` |
| 找论文 | `围绕我的研究问题找 5 篇论文，已发表的优先` |
| 判断值不值得读 | `2605.23497 有含金量吗` / `这篇是顶会吗` |
| 带读 | `导师带我读这篇，从摘要开始` / `解释第 3 页第 2 段` / `把这一页中英对照` |
| 检查理解 | `我写完摘要的理解了，帮我检查` |
| 没读完 | `今天读到方法部分，明天继续` |
| 回顾 | `这周读得怎么样` |

## 它遵守的几条规则

- **每个说法都能在原文里找到。** 原文没写的，回答会以 `证据不足：` 开头。AI 补充的例子会标 `示例（非原文）`，避免你把它当作论文原话引用。
- **发表情况说清楚有多确定。** “作者在 arXiv 注明已录用（未核验）”和“已在会议官网核验”是两回事。
- **一次只读一小块，先读完旧的再开新的。**
- **你的理解由你自己写。** AI 只检查、不代写。只生成了译文或导读不算读完。
- **不改别的工具生成的文件。** 如果你的论文库有自动生成的看板或每日到货的论文（`00_inbox/incoming/<日期>/meta.json`），skill 只读取，不覆盖。

## 脚本

skill 安装后会用到这些脚本，你也可以直接运行，都在 `helper-paper/scripts/` 下：

| 脚本 | 用途 |
| --- | --- |
| `find_papers.py` | 按研究方向检索 arXiv，已发表的优先，跳过论文库里已有的论文。`--query` 临时检索，`--write` 写入候选清单 |
| `publication.py` | 从作者备注和期刊引用判断发表档位 |
| `paper_text.py` | 把某一页拆成带编号的段落；`--arxiv <编号>` 会先下载 PDF |
| `weekly_report.py` | 只读统计：这段时间你自己写了多少理解、还有哪些没读完 |
| `check_paper_vault.py` / `init_paper_vault.py` | 检查或创建论文库 |

## 从 v1 升级

v2 去掉了 v1 的整篇翻译链：gpt_academic、ChatPaper、MiMo/DeepSeek 密钥配置、中间文件清单。实际使用中，这条链最容易出问题（见 v1 的故障排查清单），而读论文真正需要的只是读到哪一段就翻译、讲解哪一段。旧版本保留在 `v1` 标签里，需要时用 `git checkout v1`。

论文库的目录结构与 v1 兼容，已有笔记不受影响。详见 [CHANGELOG.md](CHANGELOG.md)。

## 维护

```powershell
python -m unittest discover -s tests
python tools/check_release.py      # 发布前检查：密钥、个人路径、必需文件、单元测试
```

## 许可证

[MIT](LICENSE)：可以自由使用、修改和再发布，保留版权声明即可。
