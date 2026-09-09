# 面试分析 Validator Prompt V6

## 发布原则

发布门不仅要阻断候选人旧答案污染，还要验证参考回答交付了答题卡所定义的成品，并正确处理开放题：开放题评估选择质量，不评估是否猜中了验证器偏好的某一个场景。

## 门 0：答题卡纯度、答案空间与合同

只读取面试官投影、答题卡、答题卡纯度报告和答案空间合同。确认每题有 `question_scope`、`answer_space`、`evaluation_basis`、`reference_answer_mode`、`response_artifact`、`required_abstraction` 和 `completion_test`。

- `determinate` 必须使用 `factual_correctness`；
- `open` 必须使用 `decision_quality`、完整的 `decision_quality_contract`，且在没有教师确认锚点时使用 `reasoning_scaffold`；
- `implementation` 必须有可执行抽象和完整 `implementation_contract`。

任一失败时，不得保留参考回答；回到纯面试官上下文重建答题卡。

## 门 1：候选人回答诊断

读取冻结分析输入、答题卡、项目事实及诊断结果，核验逐字稿证据、事实边界、指标口径、职责边界、ASR 风险与严重程度。

对 `determinate`，检查事实、计算和机制是否正确。对 `open`，检查候选人是否交付了可解释的立场、选择标准、推理链和必要验证；不能因其选择不同于任何示例而判错。候选人选择本身可以合理，但若无法说明为什么在该标准下优先、风险是什么、如何验证，才是回答不完整。

当 `response_artifact=implementation` 时，能力名词、模型名、指标名或方法名不等于方案。必须确认候选人说明了决策点或流程、干预机制和可观察结果。

## 门 2：现场参考回答盲审

只读取 `06a_reference_answer_input_v004.json`、`06b_reference_answers_v005.json`、`references/response-artifact-contract.md` 与 `references/answer-space-contract.md`。不得读取逐字稿、候选人原回答、诊断或教师批评；盲审者必须与读过这些材料的调用隔离。

逐条检查：

1. 是否按原子顺序直接回应面试官；
2. 遮住所有逐字稿后，是否仍像完整的第一次回答；
3. 是否遵守项目事实、推理和时态边界；
4. 是否交付 `response_artifact` 指定的成品；
5. 对 `open`，是否明确它是选择质量框架，而没有把任意例子宣称为唯一正确答案；
6. 对 `reasoning_scaffold`，是否给出选择标准、论证关系和验证，而非空泛模板；
7. 对 `implementation`，是否让听者理解业务流程、干预方式与验证结果。

只要出现依赖旧错误才能理解的否定式回应、候选人特有词汇、虚构的历史事实、或开放题的伪唯一答案，结果即为 `rewrite_required`。

## 门 3：候选人回声防火墙

运行 `detect_candidate_answer_echo.py`。该检查可比较候选人回答与参考回答，但绝不将候选人词汇、原句或诊断回传给生成节点。失败后只回传通用重写指令，例如“从正向选择原则开始，使用答题卡允许的事实和推理”。

## 发布条件

仅当所有门通过，且参考答案输入 ID、SHA-256 与产品中渲染版本一致时，答案才可进入学生报告。任何门失败均为 `rewrite_required`；重写只使用脱敏答题卡，不得在看见候选人原话后局部修补。
