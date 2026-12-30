# 经验案例库 · v0.4.4 种子快照

更新时间：2026-12-31（Asia/Shanghai）

这是公开自述案例索引，不是官方录取数据库。完整字段规范与引用限制见 [`../case-evidence.md`](../case-evidence.md)。

| 项目 | 数量 |
|---|---:|
| 符合条件的核心案例记录 | **128** |
| 2025招生年度 | 40 |
| 2026招生年度 | 88 |
| 自述总分≥400或“400+／一战400+” | **42**（含36条确切数值≥400；另6条为“400+／410+／425+”等下限表述） |
| 有明确数值总分 | 70 |
| 来自高校官网/作者仓库等A级一手来源 | 31 |
| B级公开全文/社区收录 | 43 |
| C级仅标题或搜索摘要 | 54 |
| 有结构化`background_profile` | **40**（其中35条标注双非/二本/民办/三无） |

**已到128条，优先补充双非背景，但距“几百条核心案例”仍有差距**：去重后能说明来源与入选口径的是这128条。更多可见命中是广告、讲义、择校分析、非计算机专业、22408低于400或只有标题无法确认条件。C级54条仅标题/摘要，不能像全文一样用来推断方法细节。`cases/*.jsonl`只放已经过筛选的案例；不要把未核实线索算成案例。

## 分布（会用于回答时给分母）

- 学校分布以北京大学25、南京大学22、复旦大学10、中国科学技术大学8、浙江大学6为主；其余多为1–4条，仍有12条校名未明确。完整分布用 `python scripts/cases.py stats` 读取，不把旧快照统计当新数据。安徽大学1条是因为 **11408初试400** 入选（学校211），不要误列为985。官网人物稿含清华软件工程（自命题）、北航软件、山东大学、中央民族大学、东北大学、电子科大等；多数未给初试分/考试代码，不作为数学一/408难度证据，也不全等于11408。
- **双非背景专项**：40条有`background_profile`，其中35条标注双非/二本/民办/三无。可按`python scripts/cases.py search --has-profile --contains 双非`查。含北大软微408（GPA3.64/5、CET4 574/CET6 500、ACM）、哈工大11408（CET4 527/CET6 503）、山东大学22408 385（自动化GPA3.1/5、蓝桥国二国三、0科研）、华科11408 364三无（CET4 460/CET6未过、无科研竞赛）、南大374（跨考GPA2.5、无科研竞赛）、华东师大419、湖州师范钟舒晴/李佳杰/包俊杰、以及**中国海洋大学22408 420（西南双非一本、自述无科研无竞赛无项目）**、**复旦大学22408双非二战350+（四级500、六级443、无科研、竞赛一国三二省三）**等。也补了4篇211背景详细的对照自述。**`null`是不披露，不表示没有；结构上仍偏成功样本，不能据此推因果或概率。**
- 年份与分数多数来自个人自述；B级公开合集正文和图片范围见每条 `content_scope`，`C_`开头只保留标题/摘要说法。
- 学校/专业高度集中，是“种子库”不是全国代表性样本；**不能据此估计录取概率、平均提分效率或歧视情况**。

## 字段

`cases/`目录下六个来源分片，每行一条JSON（UTF-8 JSON Lines）：`pku.jsonl` 19、`nju.jsonl` 20、`bili.jsonl` 13、`official-web.jsonl` 26、`github-self.jsonl` 4、`web-snippets.jsonl` 46。脚本会合并分片并按`case_id`校验唯一性。

- `case_id`：稳定ID；引用案例用这个ID。
- `admission_year`：2025或2026招生年度。
- `exam_code`：明确写“11408”才可作为11408案例；“未说明”不假定。
- `school, school_level, program, outcome`：公开自述/报道中的学校、层次、项目、结果。
- `score_total`：原始明确总分；未给/仅“400+”为null。`score_claim`保留“400+”“初试第一”等原文摘要；`score_breakdown`按可得填。
- `undergrad, attempts, background, tags`：能核到的背景；无则null/空列表。
- `background_profile`（可选，v0.4起）：`undergrad_tier, gpa, rank, cet4, cet6, research, competitions, internships, projects, retest_prep`。原文未提及为null；自述明确“无”才写“自述无…”。保留原文口径，不换算、不猜。
- `source_platform, source_url, source_locator, source_date`：来源位置；`source_locator`常为文件/章节标题。
- `provenance`：A/B/C级，见 `case-evidence.md`。
- `content_scope`：只读标题、片段、全文镜像、官方摘要、个人repo等。
- `selection_basis`：因985录取、11408初试400+或两者入选。
- `possible_duplicate`：跨平台疑似同人（未重复计数或已附other_urls）。
- `caveat`：该条特有局限。

## 查询

在skill目录下使用Python3（只用标准库）：

```text
python scripts/cases.py validate
python scripts/cases.py stats
python scripts/cases.py search --year 2026 --min-score 400 --limit 10
python scripts/cases.py search --school 北京大学 --tag 跨考 --limit 10
python scripts/cases.py search --has-profile --contains 双非 --limit 20
python scripts/cases.py search --exam 11408 --provenance A --limit 10
python scripts/cases.py show nju-cs25-03
```

`search`只是查库，不验证网络原帖现在是否存在。原帖可能被作者编辑/删除；引用时给URL、日期与等级，不把自述写成官方事实。

## 来源组

- 北京大学软微经验合集（公开GitHub仓库 `yahoofunny/blog`，25篇中19篇符合近期个人一手条件；全文镜像可读，原帖多指向知乎/小红书）。
- 南京大学计算机考研经验Wiki（`nju-kaoyan/nju_cs_25.wiki` 15篇、`nju_cs_26.wiki` 5篇；全部经985录取口径纳入，具体分数缺失见行）。
- 中科大计算机学院官网、山东理工/湖南科技学院/青岛工学院/九江学院等双非本科官方人物稿、华东师大/复旦/电子科大/清华/东北大学等高校官网个人自述、作者README、安徽大学数学中心官网报道等A级来源。
- B站、知乎、小红书公开搜索元数据用于C级补充；只读标题/摘要，未绕过登录或访问限制。

## 使用硬边界

1. 回答中要区分“128条中有X条”与“大多数考生”；不能由本库推总体或因果关系；C级最多只能作线索，不能说“他们研究了…”。
2. C级只能说明标题声称，不要描述其视频/全文的细节；A级也不是录取官方审核。
3. 不把此库当作择校官方数据；录取线/均分/复录比仍用 `admissions-evidence.md` 的官方原文与计算。
4. 后续增量追加新文件或提升版本，保留历史；不编造充满数字的“几百条”。若用户要数百条，需补充可直接读取的来源导出。
