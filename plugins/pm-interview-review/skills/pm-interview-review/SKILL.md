---
name: pm-interview-review
description: 基于同一期项目课件与真实面试逐字稿，完成产品经理校招面试复盘，并同步沉淀仅供教研审核的面试官提问链。凡是用户要求分析产品经理面试录音或逐字稿、按期数匹配项目课件、核对项目事实和指标、输出问题清单与现场参考回答、调整面试分析 Prompt、回放历史案例，或从真实面试中积累提问逻辑时，都应使用本 Skill。
---

# 产品经理面试复盘

## 数据边界

本插件只包含流程资产。项目课件、原始逐字稿和录音、cases/、interviewer_bank/ 和报告均留在用户的私有数据工作区，不能提交到插件仓库。

先定位数据根目录 DATA_ROOT：优先使用用户明确指定的位置；否则仅当当前目录有 config/courseware_catalog.json 时使用当前目录。无法确定时，先请用户提供私有数据工作区，不得跨期猜测项目。

插件根目录 PACK_ROOT 为本 Skill 所在的 pm-interview-review 文件夹。数据根目录应包含 config/courseware_catalog.json、cases/、interviewer_bank/ 和 catalog 指向的课件文件。

## 选择模式

1. 完整分析：用户给出期数与新逐字稿或录音。
2. 课件建档：用户新增期数或课件，只更新 courseware_catalog.json。
3. Prompt 回放：用户要求调 Prompt 或比较版本，复用 cases/case_id/05_analysis_input.json，只重跑分析、质检和报告。

## 完整分析顺序

1. 检查期数、逐字稿或录音和可选简历，给逐字稿编号，保存 01_transcript_clues.json。可使用 PACK_ROOT/scripts/prepare_transcript.py。
2. 只在该期课件中匹配项目，输出 02_course_selection.json。学生不填项目名；使用自我介绍、追问、指标、功能线索匹配。可使用 PACK_ROOT/scripts/match_projects.py。
3. 对每个 substantive 项目加载全部课件和声明的上下文项目，不能只读检索片段。
4. 使用 prompts/02_project_rebuild.md 建项目事实卡，输出 03_standard_project_project_id.json。事实卡包含背景、用户、问题、流程、已做或未做、职责、指标口径、实验、结果和上层业务关系。商业化项目还要建立资金账本。
5. 使用 prompts/03_qa_split.md 拆连续追问并跨全场聚合，输出 04_qa_items.json。
6. 在学生报告前运行旁路：读取 prompts/07_interviewer_logic_mining_v001.md、references/interviewer-logic-contract.md 和方向分类，生成 09_interviewer_question_chains.json；随后运行 append_question_chains.py，把候选项追加到 DATA_ROOT/interviewer_bank。不得自动形成正式题库，也不得让学生看到候选队列。
7. 使用 prompts/04_student_narrative.md 重建学生实际讲出的叙事，课件不能替学生补答。
8. 合并为 05_analysis_input.json；读取 prompts/05_interview_analysis_active_v014.md 和 config/analysis_corrections.json，输出诊断。
9. 使用 prompts/06_validator_v001.md 独立质检；有疑点保留并标记需老师复核。
10. 最后输出学生报告。聊天窗口同样使用固定格式。

## 诊断边界

- 事实、数字、阶段、因果或职责有可验证反向证据，才判事实冲突。
- 学生没讲不等于讲错；课件没写不等于学生错。
- 面试官前提错误时先一句话澄清，再直接回答其真正问题；不能按错误前提补造能力。
- 课件未给绝对数据但数据闭环被合理质疑时，可给出合理推导示例；必须标记为需导师确认的推导，而非已核实事实。
- 候选人原回答必须从逐字稿回取，不能润色、补全或写成第三人称摘要。
- 无音频不得臆测语速、音量或磕巴；只能报告有原话依据的结论后置、重复绕圈、归责或自我否定。

## 学生报告格式

只输出真正有问题的题目，每题依次给出：面试官原题、候选人原回答、本质想问什么、回答哪里不好、应该怎么回答。

参考回答前一两句必须直接回答原题，口语化且控制在 1 到 2 分钟。不要出现课件路径、证据编号或课件写明等内部来源话术。最后仅总结三项主要失分原因、问题类别、最影响结果的问题和下一场最优先修正的能力。

## 回放

调 Prompt 时保留 05_analysis_input.json 不变，复制为新版本并比较新旧输出。报告说明新增或消失问题、严重程度变化、改进或退化和仍需老师判断项；未经用户确认，不更新生效版本。

## 读取路线

- 全流程：references/workflow.md
- 回答意图：references/question-answer-contract.md 与 answer-intent-and-scope.md
- 逐字稿保真：references/transcript-fidelity.md
- 商业化口径：references/financial-ledger.md
- 岗位意向与表达：references/career-alignment-and-expression.md
- 诊断与报告：references/diagnostic-rubric.md 与 output-contract.md
- 提问链：references/interviewer-logic-contract.md

