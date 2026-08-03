# 面试官提问逻辑旁路：输出与存储约定

## 用途与边界

本产物从完整面试 Review 的同一份原始问答中自动生成，但与学生诊断严格隔离。

- 用途：积累真实面试官提问逻辑，为未来新项目预测题目提供证据。
- 不用于：给当前学生判错、计算学生能力分数、把学生错题写入通用题库。
- 可见性：默认仅老师与教研可见；学生报告不展示内部题库候选项。

## `09_interviewer_question_chains.json`

```json
{
  "schema_version": "1.0",
  "case_id": "case_007",
  "mining_prompt_version": "v001",
  "generated_from": {
    "qa_items_path": "cases/case_007/04_qa_items.json",
    "course_selection_path": "cases/case_007/02_course_selection.json",
    "project_fact_paths": [
      "cases/case_007/03_standard_project_tencent_video_wechat_plugin_app_pull.json"
    ]
  },
  "candidate_chains": [
    {
      "chain_id": "IQC-case_007-001",
      "project_id": "tencent_video_wechat_plugin_app_pull",
      "source_question_ids": ["Q002"],
      "source_transcript_evidence_ids": ["T00034", "T00035"],
      "direction": {
        "primary_direction": "commercial_ads",
        "secondary_directions": ["growth_monetization"],
        "scenario_tags": ["站外导流", "指标口径", "流量分层"],
        "direction_confidence": "medium",
        "basis": "项目涉及站外拉端、用户价值分层与双边商业收益。"
      },
      "main_question": "拉起率和转化率是多少？",
      "follow_up_path": ["分母是什么？", "总机会池是否等于单推可触达流量？"],
      "trigger_condition": "候选人报出结果或比例，但未定义分母、时间窗口和可触达范围。",
      "interviewer_intent": "验证指标口径、增长漏斗和商业取舍是否真实掌握。",
      "evidence_sought": ["指标分子和分母", "实验流量范围", "业务收益与成本"],
      "stop_condition": "候选人能说明统一口径、分层策略及另一端业务影响。",
      "domain_modules": ["指标口径", "增长漏斗", "机会成本"],
      "genericity": "direction_specific",
      "candidate_strategy_title": "指标分母、时间窗口与可触达范围核验",
      "intent_confidence": "high",
      "bank_status": "candidate",
      "teacher_review_required": true,
      "notes": ""
    }
  ],
  "non_extractable_reasons": []
}
```

### 字段规则

- `chain_id` 在同一 `case_id` 内唯一，建议为 `IQC-<case_id>-<序号>`。
- `source_question_ids` 只能引用 `04_qa_items.json` 中实际存在的题号。
- `source_transcript_evidence_ids` 只能引用原始逐字稿的证据编号。
- `main_question`、`follow_up_path` 尽量保留面试官原意；可以删除口头语，但不能变造成新问题。
- `trigger_condition` 描述答案信息的缺失形态，不评价具体学生。
- `interviewer_intent` 是基于问题链的推断，必须用 `intent_confidence` 表示把握。
- `direction.primary_direction` 只能使用 `config/interviewer_direction_taxonomy.json` 中的方向 ID。
- `genericity=company_specific` 的内容保存为证据，但不得进入正式策略库。

## 题库状态流转

```text
case artifact → occurrences.jsonl → review_queue.jsonl → strategy_cards.json
                   raw evidence       老师待审          已审核策略
```

1. `candidate`：自动挖掘结果，不能用于正式模拟出题。
2. `approved`：老师确认有通用性或方向适配性后，才可写入 `strategy_cards.json`。
3. `rejected`：保留审核记录，不再用于出题。

## 隐私与引用

- 题库只保存 `case_id`、问题 ID、逐字稿证据 ID 和抽象化提问逻辑。
- 不保存学生姓名、联系方式、简历内容或无关个人信息。
- 需要回看原话时，通过 `case_id` 在受控案例目录中定位；不要把完整逐字稿复制进题库。



