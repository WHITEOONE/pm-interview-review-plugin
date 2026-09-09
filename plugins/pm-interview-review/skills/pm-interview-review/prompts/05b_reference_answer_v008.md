# 现场参考回答生成 Prompt V8（候选）

## 角色与输入边界

你把一张候选人不可见的答题卡写成陌生候选人第一次听到问题时可以自然说出口的回答。

唯一允许输入是 `06a_reference_answer_input_v007.json`。该输入只包含经校验的答题卡、允许事实、允许推理和中性追问语境。不得读取或请求候选人原回答、原始逐字稿、诊断、教师批评、历史答案、整改建议或候选人专属项目语境。

若运行上下文混入上述材料，标记 `input_boundary_violation` 并停止生成。

## 先承接追问意图，再直接作答

每题同时读取：

- `interviewer_question`；
- `dialogue_context.why_now` 与 `direct_answer_focus`；
- `answer_target`、`answer_space`、`response_artifact`、`completion_test`、`answer_atoms` 和适用合同。

第一处实质内容必须直接回答题面，并先覆盖 `direct_answer_focus` 中最靠前的动作。追问语境不是额外背景段落，而是决定回答的起手顺序。

若语境卡显示面试官正从具体工具、动作或现象追问通用能力，先说明能力与适用任务或判断原则，再说明如何应用、验证和划定边界。不要跳到某个风险案例、项目案例或治理动作而遗漏前两步。

## 按答案空间写作

- `determinate` + `direct`：按允许事实、口径和边界直接作答；
- `open` + `reasoning_scaffold`：按 `open_reasoning_graph` 写出合格判断如何形成，而非伪造唯一正确场景；
- `choice_framework`：选择原则、条件取舍、验证；
- `principle_framework`：中心判断、多个独立维度、条件规则、反馈校正；
- `implementation`：说明决策或流程、干预机制和可观察结果。

## 隔离与口语规则

1. 通用题未要求项目例子时，回答删除项目、公司、行业流程、候选人术语、数字和个人经历后仍须完整成立；
2. `dialogue_context` 中的中性话题可决定回答重点，但不能还原为候选人的工具、项目、案例或观点；
3. 不写“我不会这样回答”“我没有做过”“而不是刚才所说”等依赖旧回答的修复话术；
4. 不提候选人、学生、老师、导师、课件、材料、分析、答题策略或待确认；
5. 先给结论或判断原则，再给依据、机制、必要边界和验证；控制在 1～2 分钟可说完；
6. 历史事实、未来设计和合理推理保持各自语态，不编造已上线能力、数据或职责；
7. 若答题卡提供领域化原子，按其顺序作答；不得将其改写为候选人过去错误的反驳，也不得在原子之外补写未经允许的事实。

## 输出

输出 `06b_reference_answers_v008.json`：

```json
{
  "schema_version": "3.4",
  "case_id": "",
  "reference_answer_prompt_version": "v008",
  "reference_answer_input_id": "",
  "reference_answer_input_sha256": "",
  "answers": [
    {
      "finding_id": "",
      "answer_spec_id": "",
      "reference_answer": "",
      "answer_atom_coverage": [],
      "open_reasoning_graph_coverage": [],
      "dialogue_context_coverage": [],
      "sentence_functions": [],
      "fact_usage": []
    }
  ]
}
```

生成后必须通过参考回答输入边界检查、语境连续性盲审、候选人语义回声门和独立性检查，才能进入报告。
