# 工作流与运行产物

## 1. 课件建档模式

输入：

- 期数；
- 该期课件目录；
- 可选的人工项目名称、别名和业务线。

流程：

1. 枚举课件目录中的支持文件。
2. 读取文件名、标题、正文概要、表格标题和可读图片文字。
3. 按业务线和项目聚类；无法确认时保留为待审核项目，不强行合并。
4. 为每个项目生成稳定的 `project_id`。
5. 记录项目名称、别名、业务线、文档绝对路径、上下文依赖、摘要、业务/功能/指标线索和文件哈希。
6. 人工确认后写入 `config/courseware_catalog.json`。

课件原文不复制进目录文件。

## 2. 自动项目匹配

学生端必填：

- 期数；
- 面试录音或逐字稿。

学生端可选：

- 简历；
- 公司、岗位和面试轮次。

学生端不需要填写项目名称或业务线。

匹配流程：

1. 从逐字稿和简历独立提取项目名称、功能、方案、指标、实验和职责线索。
2. 只读取该期的项目目录，不读取其他期数。
3. 可以运行 `scripts/match_projects.py` 做确定性候选预匹配。
4. 使用当前课件定位Prompt核对语义和证据上下文。
5. 区分：
   - `substantive`：有项目讲解、追问或连续回答；
   - `mentioned_only`：只在自我介绍、简历或项目列表中出现；
   - `not_matched`：证据不足。
6. 只把 `substantive` 项目加入 `load_project_ids`。
7. 根据目录中的 `documents`、`context_documents` 和 `context_project_ids`制定加载计划。
8. 多个同等候选会改变分析结论时，展示候选供学生点击，不要求手动输入项目名。

输出 `02_course_selection.json`，至少记录：

- `matched_project_ids`
- `analysis_project_ids`
- `mentioned_only_project_ids`
- `load_project_ids`
- `document_load_plan`
- 匹配证据和置信度

## 3. 完整分析模式

一次完整运行建议产生：

```text
cases/<case_id>/
├─ case.json
├─ 00_run_meta.json
├─ 01_transcript_clues.json
├─ 02_course_selection.json
├─ extracted_courseware/
│  └─ <project_id>/
├─ 03_standard_project_<project_id>.json
├─ 04_qa_items.json
├─ 09_interviewer_question_chains.json
├─ 05_student_narrative_<project_id>.json
├─ 05_analysis_input.json
├─ 06_analysis_result_<prompt_version>.json
├─ 07_validation_<prompt_version>.json
└─ 08_report_<prompt_version>.md
```

`09_interviewer_question_chains.json` 是内部旁路产物。其编号沿用“教研沉淀产物”约定，不表示它必须在 `08_report` 之后生成；实际可以在 `04_qa_items.json` 完成后并行生成。

### 3.2 商业化资金流账本

项目课件或问答出现ROI、收入、成本、利润、eCPM、分润、补贴、佣金、预算、资金池或结算时，在生成 `03_standard_project_<project_id>.json` 的同时读取 `references/financial-ledger.md`，建立 `financial_ledger`。

账本先写付款方、收款方、财务角色、口径、周期、课件证据和防重计提示；再进入学生回答诊断。课件不包含最终收入或完整ROI分子时，记录为不确定项，不能用分润、预算或资金池局部数反推成真实项目收入。

### 3.1 自动面试官提问逻辑沉淀

触发条件：每次完整分析已生成 `04_qa_items.json`。

输入：

- `04_qa_items.json`；
- `02_course_selection.json`；
- 相关的 `03_standard_project_<project_id>.json`；
- `config/interviewer_direction_taxonomy.json`；
- `prompts/07_interviewer_logic_mining_v001.md`。

流程：

1. 将主问题和父子追问还原为连续提问链。
2. 判断面试官继续追问时希望验证的能力、事实或决策，而不评价学生。
3. 根据业务机制、指标和场景标记主方向、次方向和场景标签。
4. 将每条链标记为 `generalizable`、`direction_specific`、`company_specific` 或 `uncertain`。
5. 写入 `09_interviewer_question_chains.json`。
6. 调用 `scripts/append_question_chains.py`，将候选链追加到 `interviewer_bank/occurrences.jsonl` 和 `interviewer_bank/review_queue.jsonl`。

约束：

- 不读取 `06_analysis_result_*`、`07_validation_*` 或 `08_report_*`，避免将学生失分结论污染题库。
- 所有记录先是 `candidate`，且必须老师审核；不能自动成为正式出题策略。
- 逐字稿无有效面试官提问时，写空数组和原因，不强行生成。
- 旁路失败不影响学生报告，但要在 `00_run_meta.json` 中记为 `interviewer_logic_mining_failed`。

## 4. Prompt回放模式

只读取：

- `05_analysis_input.json`
- 指定的分析Prompt版本
- 诊断标准
- 输出约定
- 质检Prompt

不得刷新：

- 项目选择；
- 课件提取；
- 课件标准逻辑；
- 问答拆分；
- 学生项目叙事。

如果用户确实要刷新这些内容，应新建一次准备运行并生成新的 `analysis_input_id`，不要覆盖原固定输入。

## 5. 项目选择状态

`selected`

- 多个独立、具体的逐字稿线索指向同一项目。

`needs_confirmation`

- 存在两个或以上合理候选，且选择会影响分析结论。

`project_unresolved`

- 没有足够项目线索，或者课件目录中没有合理候选。

`generic_only`

- 面试未讨论课程项目，只包含通用产品、行为或岗位问题。

## 6. 多项目面试

一场面试可能同时讨论多个项目。处理时：

1. 为每个项目建立独立问答组。
2. 分别加载每个项目的完整课件。
3. 分别重建学生项目叙事和诊断。
4. 将跨项目自我介绍或职责表达放入 `cross_project_items`。
5. 最后合并为一份报告，不能把一个项目的事实用于判断另一个项目。

## 7. 缓存失效

项目标准逻辑缓存至少记录：

- 所有源文档的SHA-256；
- 课件重建Prompt版本；
- 生成时间；
- 提取限制。

任一源文档哈希变化时默认失效。

只修改面试分析Prompt时，项目标准逻辑缓存不失效。



