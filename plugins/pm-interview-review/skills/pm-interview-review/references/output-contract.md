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
  "schema_version": "1.0",
  "case_id": "case_001",
  "analysis_input_id": "case_001-input-v001",
  "analysis_prompt_version": "v001",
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
      "improved_answer": "",
      "teacher_review_required": false,
      "uncertainty_reason": ""
    }
  ]
}
```

## validation

```json
{
  "schema_version": "1.0",
  "case_id": "case_001",
  "analysis_prompt_version": "v001",
  "overall_status": "pass",
  "finding_checks": [
    {
      "finding_id": "F001",
      "status": "pass",
      "issues": [],
      "recommended_action": "keep"
    }
  ],
  "global_issues": []
}
```

`recommended_action`只使用：

- `keep`
- `revise`
- `downgrade_confidence`
- `teacher_review`

## 聊天窗口报告渲染

只要用户要求直接展示分析结果，每条finding必须完整渲染以下五个小节，且顺序固定：

1. `面试官原题`
2. `候选人原回答`
3. `本质想问什么`
4. `回答哪里不好`
5. `应该怎么回答`

不得用`diagnosis`摘要、finding编号或内部证据列表替代这五节。“候选人原回答”必须逐字稿保真：按关联的候选人原始说话轮次、时间顺序直接呈现；只允许删除无语义口头语和完全重复，不得改成“候选人称/认为”的第三人称摘要，不得润色、纠错或补全。聊天窗口的学生可见版本不得展示课件证据、课件路径、内部证据编号、材料来源话术或待确认原因；这些内容只保留在老师侧报告或内部对象中。质检结论如需展示，也只能作为第五节之后的简短补充，不能打断上述主结构。



