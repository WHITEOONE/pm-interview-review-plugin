# V27 单 Agent 回答素材账候选结构

## 目的

在不增加模型调用、不使用多 Agent 的前提下，降低参考答案被学生原回答的句式、顺序和反驳路径锚定的概率；同时让历史题、合理推演和个人经历缺口具有不同处理方式。

## 单 Agent 顺序

1. 复用 V27 的课件匹配、标准项目事实、问答拆分和中性题目语境；
2. 为每个待分析问题建立题目合同：直接子问、历史/未来/通用时态、回答顺序和事实需求；
3. 建立 `06a_answer_material_ledger_v001.json`，每一条素材只能属于以下之一：
   - `verified_course_fact`：课件或事实卡明确支持；
   - `candidate_stated_constraint`：学生明确陈述的背景或项目约束，只保留事实，不保留原句、论证顺序或表达方式；
   - `reasoned_inference`：由题目和业务机制可合理推出的逻辑，必须附导师确认点；
   - `personal_fact_missing`：涉及真实个人经历但材料没有事实支持。
4. 再做学生回答诊断；诊断只描述缺口和证据，不能产生答题话术；
5. 参考答案只使用素材账重组：历史题按“结论—依据—动作—验证”组织，未来题按“方案—依据—机制—验证”组织，通用题按“观点—维度—边界”组织；
6. 生成前自检每一项关键主张的素材来源。`reasoned_inference` 可生成完整示范答案，但报告老师侧须附导师确认点；`personal_fact_missing` 只能生成可替换示范，不得声称学生真实做过。

## 不是硬隔离

同一 Agent 已见过学生原回答，不能承诺真正遗忘。素材账的价值是强制答案从可审计的主张重组，而不是从学生旧答法继续补丁。自检要检查“若删掉学生回答，这段是否仍可由素材账独立生成”。

## 素材账结构

```json
{
  "question_id": "",
  "answer_mode": "verified_reference | reasoned_draft_needs_confirmation | illustrative_template",
  "question_contract": {
    "temporal_stance": "historical_recount | future_design | general_judgment | hybrid",
    "direct_subquestions": []
  },
  "materials": [
    {
      "claim": "",
      "source_type": "verified_course_fact | candidate_stated_constraint | reasoned_inference | personal_fact_missing",
      "source_ids": [],
      "usable_in_answer": true
    }
  ],
  "teacher_confirmation_points": []
}
```

## 素材完整性与证据支持范围

materials 的 claim 必须包含可读完整事实，不能只填 source_ids。保留与原子相关的对象、方法、样本、结果及口径，在既有 claim/notes 中说明其支持范围。来源分级和个人事实缺口规则不变。

从完整允许事实中挑选相关材料后再诊断。足以改变判断的重要支持性证据须记录采用位置或不采用原因，不把全部课件塞进每题。学生的项目否定陈述经范围核对后才作事实约束，不能覆盖已有证据。本规则仍由同一Agent执行，不新增节点或隔离承诺。

## V002｜压缩时保留行为归属

仅当本题既有考点需要用个人行为作证，核对摘要与所引证据：在现有 claim 中保留与该判断直接有关的本人行动、依据及外部支持各自的来源。若合并会抹去谁提出、谁判断或谁推进，使用原有素材条目分开记录。不得将个人判断压成团队结果，也不得把外部结论或团队资源归为个人行动。没有证据的归属保留未知。只提取中性事实，不复制旧答思路，不在其他题追加职责。
