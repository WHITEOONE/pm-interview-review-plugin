---
name: pm-interview-review
description: 工作区产品面试复盘正式流程，适用于新分析和冻结回放。
---

# 运行约束

这是工作区单 Agent 正式执行结构。先读工作区 插件 Skill 根目录的 SKILL.md 与 config/prompt_registry.json。按 active_versions 逐项实际读取本次任务所需完整快照，manifest.json 的 overrides 对应注册表正式路径。以下 8 个阶段替代旧的分题至质检执行顺序；保留主 Skill 的参考资料、原题保真、课件处理、报告和版本迭代规则。每个语义步骤由同一 Agent 完成，脚本只验证依赖及结构。

新分析：先按主 Skill 完成 1–4，提交 split 后复用 split/qa.json 保存 04_qa_items.json，packages 通过后复用 packages/packages.json 和 package_check.json 为 04a 产物。按主 Skill 5a 仅对新面试执行一次提问链候选沉淀（不得自动批准，失败记录且不阻塞）。再按主 Skill 6–7 完成学生叙事与 05_analysis_input.json 冻结，然后继续 context。题库和诊断互不回流。回放：只用已有冻结输入，不刷新原件、不重复入库。不得把本地测试样例当成用户输入。

在私有数据工作区根目录执行，资源路径指向插件，cases/ 等数据路径相对当前工作目录。每次只做当前一步。先运行 python -B "<Skill 目录>/releases/execution_integrity_v002/pipeline.py" RUN status。RUN 为新的标识符。每一步独立提交 JSON {"previous":"上一步打印的摘要，起点为 start","data":当前节点对象}，执行同一命令，将 status 换成下方阶段名及提交文件路径。记录位置为 cases/v027_execution_integrity_v002/RUN/阶段名/。提交失败不前进，修正本步；更改已通过的上游时用新 RUN。不要一次生成全套结果后补记录。

1. split：data.evidence 为 transcript_evidence.json 原数组；data.qa 按 03_qa_split_v003.md。全场用完整证据；定向窗口只能标记局部。实际答复后有新任务另立子题；角色不可靠或空回答交人工核对。
2. packages：按 03a_question_package_v002.md、question-package-contract.md，仅看 split/formation.json 中对应条目。每个问题一包，输出 question_packages；不要在任务文本里引入候选人说法。形成期确认与实质回答分开。遇到歧义分别保留共同任务及不能确定的指代。
3. context：按 05a_dialogue_context_v003.md，仅用 packages/context_input.json 中当前题及其前文。每题一张。勿用后题回推。输出 cards 及来源文件 SHA256 小写。
4. specs：按正式 answer_spec，使用 packages/projection.json、context/cards.json 和允许事实。input_mode=interviewer_only_plus_neutral_context；answer_specs 数组，question_ids 单元素。interviewer_question 按原轮次换行拼接；answer_atoms 为 direct_tasks 中 task 文本的有序数组。dialogue_context 仅保留 context_mode,topic_summary,interviewer_transition,why_now,direct_answer_focus。required_proof、comparison_or_reasoning_axes、delivery_order 为非空文本数组。其余字段按正式合同。事实材料下一步单独核对；不得把原答或评价写入任何字段。
5. materials：按本目录 material_ledger.md，items 每题一条，含 question_id、materials，空时说明 reason。有冻结文件时 data 带 case_id 和 frozen_sha256。每项含 source_type、claim、boundary、usable_in_answer 布尔值。verified_course_fact 的 project_id 对应本题；source_ids 是从该项目 course_standard_logic 访问事实文本的键与数组索引路径。candidate_stated_constraint 只写中性事实和来源轮次；reasoned_inference 写 confirm 供老师核实；personal_fact_missing 不作为事实。不得将推演当成历史。通用能力题禁带项目。
6. diagnosis：按正式 analysis 与纠正规则逐题对照。dispositions 每题记录 question_id、status (selected/not_selected/review)、reason、evidence_ids（本题回答），入选记录含 finding_id，findings 按正式合同。逐题核对原问与语境重点是否一致，不能由学生回答解决原题的指代歧义；无法消除的歧义只评价确定的部分。全场另核对岗位信号、表达主线、后续补救与反证。不能从是否举过案例直接推断能力。待复核先停下。非问题也要指出具体回答依据。逐题独立判断，展示时再按话题聚合。
7. answers：只按正式 reference_answer 和 diagnosis/reference_input.json 生成，记录 reference_answer_input_id、reference_answer_input_sha256 和 answers。勿使用中间的 projection.json 代替最终输入。
8. review：执行本目录 validator.md 的全部语义检查，逐题回到原问复核。mode=single_agent_self_review，coverage_review 写明范围、歧义与漏题复核结果。overall_status 和 finding_checks 每项 status 通过时为 pass，逐项有 finding_id、reason 及 scope、direct_answer、fact_boundary、independence、student_language 五个布尔值。失败不得交付；如需修改已冻结答案，建新运行。只有 status 返回 checked 才可引用 review/approved_answers.json 原样渲染。按原五字段、主题内拆问、末尾总结交付；教研记录不展示给学生。

回执验证文件先后依赖与来源完整性，不证明模型心理顺序或语义正确，不声称独立盲审。未执行全部阶段禁止声称完整复盘。
