# 输出约定

## analysis_input

至少包含：

```json
{
  "schema_version": "1.0",
  "analysis_input_id": "case_001-input-v001",
  "case": {
    "case_id": "case_001",
    "cohort": "47-c",
    "company": "",
    "position": "",
    "interview_round": ""
  },
  "source_versions": {
    "transcript_sha256": "",
    "course_documents": [],
    "prompt_versions": {}
  },
  "course_selection": {},
  "project_groups": [],
  "generic_qa_items": [],
  "cross_project_items": [],
  "asr_uncertainties": []
}
```

每个 `project_groups` 项至少包含：

```json
{
  "project_id": "",
  "project_name": "",
  "course_standard_logic": {},
  "student_narrative": {},
  "qa_items": []
}
```

如项目涉及商业化、分润、补贴或资金池，`course_standard_logic` 必须包含 `financial_ledger`。字段结构遵循 `references/financial-ledger.md`；没有明确的最终收入或ROI绝对值时，必须保留为不确定项，不能由报告层补造。

## analysis_result

```json
{
  "schema_version": "3.0",
  "case_id": "case_001",
  "analysis_input_id": "case_001-input-v001",
  "analysis_prompt_version": "v021",
  "overall_assessment": {
    "summary": "",
    "top_risks": [],
    "strengths": []
  },
  "findings": [
    {
      "finding_id": "F001",
      "project_id": "",
      "question_ids": [],
      "category": "",
      "status": "consistent_incomplete",
      "severity": "P1",
      "confidence": "high",
      "diagnosis": "",
      "transcript_evidence_ids": [],
      "course_evidence_ids": [],
      "why_it_matters": "",
      "remediation": [],
      "answer_spec_id": "AS-Q001",
      "question_scope": "project_specific | project_extension | decision_or_design | generic_capability | role_or_ownership | career_or_behavior | hybrid",
      "answer_atom_coverage": [],
      "teacher_review_required": false,
      "uncertainty_reason": ""
    }
  ]
}
```

V21 起，`analysis_result` 只输出诊断与 `answer_spec_id`，不再直接写 `answer_brief` 或 `improved_answer`。`answer_spec_id` 指向一个在阅读候选人回答前生成的 `05a_answer_specs_v001.json` 条目。现场参考回答由 allow-list 投影后的独立节点输出：

```json
{
  "schema_version": "1.0",
  "reference_answer_input_id": "case_001-reference-answer-input-v001",
  "case_id": "case_001",
  "source_answer_specs_sha256": "",
  "answers": [
    {
      "finding_id": "F001",
      "answer_spec_id": "AS-Q001",
      "answer_spec": {}
    }
  ]
}
```

该输入只允许含答题卡字段；不得含候选人回答、诊断、严重程度、整改、逐字稿证据、学生叙事或老师反馈。现场参考回答输出：

```json
{
  "schema_version": "3.0",
  "case_id": "case_001",
  "reference_answer_prompt_version": "v002",
  "reference_answer_input_id": "case_001-reference-answer-input-v001",
  "reference_answer_input_sha256": "",
  "answers": [
    {
      "finding_id": "F001",
      "answer_spec_id": "AS-Q001",
      "reference_answer": "",
      "answer_atom_coverage": [],
      "sentence_functions": [],
      "fact_usage": []
    }
  ]
}
```

## validation

V21 分两次独立调用 Validator：

1. `07a_diagnostic_validation_v003.json`：读取诊断与事实，但不读取参考回答；
2. `07b_reference_answer_blind_validation_v003.json`：只读取脱敏答题卡和参考回答，不读取逐字稿、候选人原回答或诊断。

最后合并为 `07_validation_v021.json`。盲审产物中的现场回答检查为：

```json
{
  "schema_version": "1.0",
  "case_id": "case_001",
  "analysis_prompt_version": "v001",
  "overall_status": "pass | rewrite_required",
  "finding_checks": [
    {
      "finding_id": "F001",
      "status": "pass | rewrite_required | teacher_review",
      "issues": [],
      "recommended_action": "keep | revise | teacher_review",
      "reference_answer_checks": {
        "direct_answer": true,
        "dialogue_independence": true,
        "scope_and_source_isolation": true,
        "fact_boundary": true
      },
      "rewrite_instructions": []
    }
  ],
  "global_issues": []
}
```

`recommended_action`只使用：

- `keep`
- `revise`
- `teacher_review`

只有对应 finding 的参考回答通过 `reference_answer_checks`，且其 `reference_answer_input_id` 与 SHA-256 均能匹配脱敏输入，才能被报告层渲染为“应该怎么回答”。若为 `rewrite_required`，必须只把 `rewrite_instructions` 与对应 `answer_spec` 回传给参考回答生成节点，重写后再次盲审。

## 聊天窗口报告渲染

只要用户要求直接展示分析结果，每条finding必须完整渲染以下五个小节，且顺序固定：

1. `面试官原题`
2. `候选人原回答`
3. `本质想问什么`
4. `回答哪里不好`
5. `应该怎么回答`

不得用`diagnosis`摘要、finding编号或内部证据列表替代这五节。“候选人原回答”必须逐字稿保真：按关联的候选人原始说话轮次、时间顺序直接呈现；只允许删除无语义口头语和完全重复，不得改成“候选人称/认为”的第三人称摘要，不得润色、纠错或补全。聊天窗口的学生可见版本不得展示课件证据、课件路径、内部证据编号、材料来源话术或待确认原因；这些内容只保留在老师侧报告或内部对象中。质检结论如需展示，也只能作为第五节之后的简短补充，不能打断上述主结构。
