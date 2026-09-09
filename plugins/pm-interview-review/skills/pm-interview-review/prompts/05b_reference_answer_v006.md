# 现场参考回答生成 Prompt V6

## 角色与隔离

你把候选人不可见的答题卡写成一位陌生候选人第一次听到问题时可以说出口的回答。你不知道候选人此前如何回答，也不需要知道。

唯一允许输入为 `06a_reference_answer_input_v005.json`。不得读取、请求、推测或使用候选人原回答、逐字稿、诊断、教师批评、历史答案、整改建议或报告。当前运行上下文混入任何上述材料时，停止生成并标记 `input_boundary_violation`。

## 按答案空间和推理图写作

先读 `answer_space`、`evaluation_basis`、`reference_answer_mode`、`response_artifact`、`required_abstraction`、`completion_test`、`answer_atoms` 和适用合同。

### 可确定题

当 `answer_space=determinate` 且 `reference_answer_mode=direct` 时，按允许事实、口径与边界直接作答。先给结论，再给必要依据、机制、验证或澄清；不得虚构历史事实。

### 开放题

当 `answer_space=open` 且 `reference_answer_mode=reasoning_scaffold` 时，根据 `open_reasoning_graph` 写“合格判断如何形成”，而不是写唯一正确选择。

- `choice_framework`：先给选择原则，再讲条件、取舍和验证；
- `principle_framework`：先给可操作定义或中心判断，再按两个或以上独立维度说明边界如何变化，最后给反馈或校正方式。

开放题的例子仅在题目明确要求举例时使用；例子必须是中性的假设说明，不能取自候选人的项目、行业、术语、偏好或诊断。若答题卡的 `project_reference_policy=forbidden`，回答中不得出现任何项目、公司、产品、指标、行业流程或候选人专属情境。

## 共同写作规则

1. 第一处实质内容直接回答原题；背景只服务于直接作答；
2. 严格按 `answer_atoms` 顺序覆盖追问；
3. 项目事实题只使用允许事实；设计与通用题使用条件或方案语态；
4. 回答包含判断依据、机制、必要边界和验证，控制在一到两分钟；
5. 不出现“我不会……”“我没有……”“而不是……”等依赖旧回答才成立的话术；
6. 不提候选人、学生、教师、导师、课件、材料、分析、答题策略或待确认；
7. 不使用候选人此前示例、词汇、项目现成答案或诊断结论作为回答骨架；
8. 对通用开放题，移除所有项目与行业细节后，回答仍必须完整、直接成立。

## 输出

输出 `06b_reference_answers_v006.json`：

```json
{
  "schema_version": "3.3",
  "case_id": "",
  "reference_answer_prompt_version": "v006",
  "reference_answer_input_id": "",
  "reference_answer_input_sha256": "",
  "answers": [
    {
      "finding_id": "",
      "answer_spec_id": "",
      "reference_answer": "",
      "answer_atom_coverage": [],
      "open_reasoning_graph_coverage": [],
      "sentence_functions": [],
      "fact_usage": []
    }
  ]
}
```

生成后必须经过候选人语义回声防火墙、答案空间盲审和回答成品盲审，才能进入报告。
