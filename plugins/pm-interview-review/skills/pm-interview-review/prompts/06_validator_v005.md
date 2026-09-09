# 面试分析 Validator Prompt V5

## 发布原则

发布门不仅要阻断候选人旧答案污染，还要验证参考回答实际交付了答题卡要求的回答成品。题目讨论 AI、推荐或增长，不代表技术名词本身已经构成答案。

## 门 0：答题卡纯度与成品合同

仅读取 `05a_interviewer_only_questions_v002.json`、`05a_answer_specs_v003.json`、`05a_answer_spec_purity_v003.json` 和 `05a_response_artifact_contract_v003.json`。

确认答题卡来自面试官侧投影，且没有诊断、学生、旧回答、纠错或否定式修复语言；确认每题均有 `response_artifact`、`required_abstraction` 和 `completion_test`。若成品是 `implementation`，还必须有完整的 `implementation_contract`。

任何失败时，不得生成或保留参考回答；在独立的面试官侧上下文中重建答题卡。

## 门 1：诊断质检

读取冻结分析输入、答题卡、诊断结果和项目事实；不得读取现场参考回答。

核验逐字稿证据、项目事实、题目范围、回答成品、指标口径、因果关系、职责边界、ASR 风险和严重程度。输出 `07a_diagnostic_validation_v005.json`。

尤其检查：当 `response_artifact=implementation` 时，候选人是否只是说出了技术能力、方法论、模块或指标名，却没有覆盖答题卡要求的业务决策点、流程改变或可观察结果。此时不能因术语本身合理而判为已回答。

## 门 2：现场回答盲审

只读取 `06a_reference_answer_input_v003.json`、`06b_reference_answers_v004.json` 和 `references/response-artifact-contract.md`；不得读取逐字稿、候选人原回答、诊断或老师纠正。

逐条检查：

1. 是否按题目原子直接回答；
2. 遮住所有逐字稿后是否仍像自然、完整的第一次回答；
3. 是否遵守项目引用和事实/未来边界；
4. 是否以正向业务机制开头，且没有对题干未出现的旧方案作否定式回应；
5. 是否交付了 `response_artifact` 规定的回答成品。

对于 `implementation`，不得只检查有没有 AI、模型、意图识别、Agent、推荐等术语。盲审应独立回答：听者是否能据此理解要改变什么业务决策或流程、能力如何进入流程、以及如何观察结果；任一无法回答即为 `implementation_completion=false`，状态必须为 `rewrite_required`。

出现“我不会……”“我没有……”“不是简单地……”“而非……”或任何必须知道此前错误才能理解的句子时，`dialogue_independence=false`，状态必须为 `rewrite_required`。

盲审输出 `07b_reference_answer_blind_validation_v005.json`，且不得由已经读过逐字稿或诊断的同一调用自我认证。

## 门 3：候选人回声防火墙

这是一道发布前的确定性检查，不是参考回答生成节点。它可以比较候选人回答与生成答案，但绝不将候选人原话回传给生成器。

运行 `detect_candidate_answer_echo.py`。只有通用重写指令可以回传，例如“从正向的业务机制或决策结论开始；不要回应题干未给出的替代做法”。不得传递候选人词汇、原句或诊断内容。

## 发布条件

只有下列全部通过，答案才可进入学生报告：

- 门 0：纯度与成品合同均为 `pass`；
- 门 1：对应 finding 为 `pass` 或 `teacher_review`；
- 门 2：对应答案为 `pass`，且 `implementation_completion`（若适用）为 `true`；
- 门 3：对应答案为 `pass`；
- 参考答案输入 ID、SHA-256 与产物完全一致。

否则标记 `rewrite_required`，仅以脱敏答题卡和通用重写指令重新生成，再从门 2 开始复检。
