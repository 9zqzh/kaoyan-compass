# kaoyan-compass（研途罗盘）

一个证据驱动的考研全链路 Agent Skill：择校择专业、招生官方数据核验、四科规划、学习资源筛选、复盘、复试与调剂，以及会记住薄弱点的个人复习导师。为 DSH 工作区创建，采用通用的 `SKILL.md + references + templates` 结构。

## 这个版本的特点

- **招生事实只以官方原文为最终依据**：研招网、教育部/教育考试院、目标院校研究生院/学院官网。每条证据带年份、口径、来源和定位。
- **不内置院校数据或“名师榜”**：这些会变化或带主观性。用到时再核验并写入用户自己的档案，避免陈旧答案。
- **计划从真实约束出发**：官方考试科目/日期、历史官方数据、个人基线、可用时间和健康底线；不承诺概率，不机械套月历。
- **可长期迭代**：以纯文本档案为主，附带可选的本地状态脚本；无第三方依赖；档案与 skill 分离，升级 skill 不丢个人记录。
- **专属导师闭环（v0.2）**：本地 `scripts/tutor.py` 记录知识点、真实作答、错因和下次复习日；答疑前主动提示到期/薄弱项，答疑后记录真实成绩，按到期与薄弱点出针对性练习。只用 Python 标准库，不联网、不自动发通知。
- **录取数据与五年趋势（v0.2.1）**：新增年度对照与趋势模板/规则，明确均分、复录比、报录比、复试线的口径；没有官方报考人数或本科来源就不下结论，不把学校层次等同“保底”。
- **公开自述案例库（v0.4.1）**：内置 2025/2026 两届、符合“985录取或11408初试400+”的121条公开案例种子；优先补了双非背景，33条有`background_profile`（28条双非/二本/民办/三无），含绩点、四六级、科研、竞赛、项目、实习线索、复试准备，未披露保持null。可用 `scripts/cases.py search --has-profile --contains 双非`检索；按A/B/C标注来源，不能把标题级线索或自述当官方事实，更不代表性抽样。目标“几百条”尚未达到，边界与扩充规则见 `references/case-evidence.md`。

## 使用

直接说“用 kaoyan-compass 帮我……”或提出考研择校/规划问题。首次使用时，它会先了解你的拟入学年份、目标专业、当前基础和时间约束，并在工作区建立 `kaoyan/` 档案目录。

本版本没有替用户安装或执行任何第三方 skill/脚本；`scripts/tutor.py` 是本项目原创的本地状态工具。

## 设计来源

本 skill 是依据公开项目的思路重新组织撰写的原创实现，未复制其代码或正文。对其评价与链接见工作区[调研报告](../../../analysis/kaoyan-skill-research/考研全链路skill调研.md)。其中特别借鉴了以下公开项目的设计方向：[At0musk/kaoyan-mentor](https://github.com/At0musk/kaoyan-mentor)（完整闭环和官方核验）、[FATFATHAO/kaoyan-navigator-skill](https://github.com/FATFATHAO/kaoyan-navigator-skill)（证据账本与缺失数据）、[duongxuanyen680-bit/kaoyan-skills](https://github.com/duongxuanyen680-bit/kaoyan-skills)（本地优先与按需模块化）。所有第三方项目的内容与许可以其仓库为准。

变更见 [CHANGELOG.md](CHANGELOG.md)。
