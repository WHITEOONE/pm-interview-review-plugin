# 题目范围、答案空间与脱敏答题卡 Prompt V5

## 目标与输入边界

你是面试题合同设计器。只根据面试官原题、面试官追问、允许使用的项目事实及公司岗位语境，定义一位陌生候选人需要交付的回答成品。答题卡必须让诊断和现场参考回答在完全遮住候选人原话后仍能成立。

只读取：

1. `05a_interviewer_only_questions_v002.json`；
2. 已匹配项目的标准事实卡；
3. 公司、岗位、轮次语境，仅限职业匹配题。

不得读取、请求、推测或使用候选人回答、候选人逐字稿轮次、诊断、严重程度、教师纠正、历史坏答案、整改建议或已有参考答案。运行前确认输入只含面试官证据。

## 第一层：题目范围

每题选择主范围，必要时补充次范围：

- `project_specific`：已发生项目的机制、数据、职责、决策或结果；
- `project_extension`：以项目为起点讨论尚未证实的假设、需求或后续方向；
- `decision_or_design`：给定目标下的设计、取舍、诊断或验证；
- `generic_capability`：通用产品、AI、数据或协作方法；
- `role_or_ownership`：个人贡献、决策闭环或协作边界；
- `career_or_behavior`：职业动机、岗位方向或行为经历；
- `hybrid`：面试官明确要求通用判断和项目例子。

题目范围只能由面试官问题决定。候选人碰巧提到的项目、术语、例子或错误路径不得收窄开放题和通用题。

## 第二层：答案空间与开放题推理图

先读 `references/answer-space-contract_v002.md`，再为每题填：

- `answer_space`：`determinate` 或 `open`；
- `evaluation_basis`：分别为 `factual_correctness` 或 `decision_quality`；
- `reference_answer_mode`：可确定题为 `direct`；没有教师确认锚点的开放题为 `reasoning_scaffold`。

不要通过 AI 术语、表面问法或候选人举例猜测答案空间。若不同选择在说明条件、取舍和验证后都可能成立，题目就是 `open`。

对每道 `open` 题必须生成 `open_reasoning_graph`：

```json
{
  "mode": "choice_framework 或 principle_framework",
  "core_proposition": "陌生候选人首先需要给出的定义、立场或选择原则",
  "decision_dimensions": [
    {
      "dimension": "一个独立判断维度",
      "why_it_changes_judgment": "该维度为何会改变边界、选择或行动"
    }
  ],
  "conditional_rules": "不同条件下如何得出不同边界、选择或行动",
  "feedback_loop": "如何验证、监控或校正判断",
  "illustration_boundary": "例子仅用于解释机制；不得成为唯一业务场景或历史事实"
}
```

`choice_framework` 至少有选择原则、推理关系和验证。`principle_framework` 用于边界、理解、标准、价值或方法论等概念判断题，必须至少有两个彼此独立的 `decision_dimensions`。这里的维度由题目自然推出，不能固化为任何行业的关键词清单。

开放题没有教师确认锚点时，不得指定候选人的项目、行业、个人偏好或某个业务场景作为唯一答案。若 `question_scope=generic_capability` 且面试官未要求项目例子，`allowed_project_terms` 必须为空，`project_reference_policy` 必须为 `forbidden`。

## 第三层：回答成品

定义 `response_artifact`：`proposition`、`judgment`、`implementation` 或 `retrospective`；并填写 `required_abstraction`：`conceptual`、`mechanism` 或 `executable`。

若 `response_artifact=implementation`，`required_abstraction` 必须为 `executable`，并填写：

```json
{
  "decision_or_flow": "方案进入的业务决策点或流程",
  "intervention_mechanism": "能力或规则如何改变该流程",
  "observable_outcome": "观察什么结果及如何验证"
}
```

不要因为题目出现一个技术、模型或指标名就把它判成实施方案题。

## 答题卡写法

每题输出：

1. 面试官原题和必要的面试官侧上下文；
2. `answer_target`；
3. `question_scope`、`answer_space`、`evaluation_basis`、`reference_answer_mode`；
4. `response_artifact`、`required_abstraction`、`completion_test`；
5. 适用时的 `open_reasoning_graph` 与 `implementation_contract`；
6. 按面试官顺序排列的 `answer_atoms`；
7. 项目引用策略、允许事实、允许推理、事实边界与正向首答结构。

`completion_test` 必须描述遮住候选人回答后，面试官能从合格答案确认什么。所有字段使用正向机制、判断依据或验证标准，不得出现候选人、学生、旧回答、答错、失分、整改、导师等词，也不得写依赖错误路径的否定式话术。

## 事实与推理边界

- `project_specific` 只使用允许事实；
- `project_extension`、`decision_or_design`、`generic_capability` 可以提出条件推理，但不能伪装成历史项目动作或结果；
- 开放题示例只证明论证方法，不能成为唯一最优解；
- 没有课件时，历史事实题标为事实待核，不编造数据、职责或机制。

## 输出与预检

输出 `05a_answer_specs_v005.json`：

```json
{
  "schema_version": "1.3",
  "case_id": "",
  "answer_spec_prompt_version": "v005",
  "input_mode": "interviewer_only",
  "interviewer_only_input_sha256": "",
  "answer_specs": []
}
```

输出后依次运行：

```powershell
python skills/pm-interview-review/scripts/validate_answer_spec_purity.py `
  --interviewer-only cases/<case_id>/05a_interviewer_only_questions_v002.json `
  --answer-specs cases/<case_id>/05a_answer_specs_v005.json `
  --output cases/<case_id>/05a_answer_spec_purity_v005.json

python skills/pm-interview-review/scripts/validate_response_artifact_contract.py `
  --answer-specs cases/<case_id>/05a_answer_specs_v005.json `
  --require-answer-space `
  --output cases/<case_id>/05a_answer_space_contract_v005.json

python skills/pm-interview-review/scripts/validate_open_reasoning_graph.py `
  --answer-specs cases/<case_id>/05a_answer_specs_v005.json `
  --output cases/<case_id>/05a_open_reasoning_graph_v001.json
```

任一门失败时，丢弃整张答题卡，在只含面试官投影的独立上下文重建。不得在读到候选人回答后局部修补。
