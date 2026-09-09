---
name: pm-interview-review
description: 面向产品经理校招训练的课件证据化面试复盘与Prompt实验工作流。学生只需提供期数和面试录音或逐字稿，Skill会从该期项目目录自动匹配项目、加载完整课件并诊断回答；每次完整分析还会自动沉淀仅供教研使用的面试官连续提问逻辑候选项。凡是用户要求分析面试录音或逐字稿、按学生期数查找项目课件、自动识别简历项目、核对项目事实与指标、输出问题清单和整改建议、沉淀真实面试官追问逻辑、调整面试分析Prompt、比较不同Prompt版本或回归测试历史案例时，都应使用本Skill。
---

# 产品经理面试复盘

## 目标

把“课件中的标准项目逻辑”和“学生在整场面试中实际讲出的项目逻辑”进行证据化比较，输出可复核的问题清单和整改建议。

同时支持在冻结输入后独立迭代面试分析Prompt，避免课件检索、问答拆分等前置节点的变化干扰Prompt效果判断。

学生端不要求填写项目名称。项目名称和业务线由期数范围内的简历、逐字稿线索自动判断。

## 工作目录

从当前工作区或最近的Git根目录确定项目根目录。项目内约定：

```text
config/courseware_catalog.json   课件项目目录
prompts/                         各节点Prompt
cases/<case_id>/                 案例输入和运行产物
interviewer_bank/                内部面试官提问链候选库与老师审核队列
```

不要移动、重命名或修改用户的原始课件、逐字稿和录音。所有中间结果写入案例目录。

## 三种模式

根据用户意图选择最小模式：

1. **课件建档模式**
   - 用户新增期数、课件或要求更新课件目录时使用。
   - 扫描指定期数的Word文档，生成或更新项目目录。

2. **完整分析模式**
   - 用户提供新面试逐字稿或录音，并要求分析时使用。
   - 执行课件定位、完整项目加载、项目逻辑重建、学生叙事重建、诊断和质检。

3. **Prompt回放模式**
   - 用户要求修改分析Prompt、比较版本或减少某类误报时使用。
   - 必须复用已有的 `05_analysis_input.json`，只重跑分析、质检和报告生成。
   - 除非用户明确要求刷新，不要重新检索课件或重建前置输入。

## 开始前检查

1. 获取或确认：
   - 学生期数，必填；
   - 逐字稿或录音路径，必填；
   - 简历路径，可选；
   - 可选的公司、岗位和面试轮次；
   - 用户主动声明的项目名称可以作为辅助线索，但不是必填项。
2. 验证输入文件真实存在并可读。
3. 读取 `config/courseware_catalog.json`。
4. 如果期数缺失且无法从案例配置或目录确定，向用户询问期数；不要跨期猜测。
5. 如果课件目录没有该期：
   - 检查用户给定的课件目录；
   - 可以进入课件建档模式；
   - 不要从其他期数替代。
6. 不要在分析开始前要求学生手动输入项目名。只有自动匹配后仍存在会改变诊断结论的同等候选时，才展示候选项目供学生点选。

## 完整分析工作流

完整流程遵循 `references/workflow.md`。核心顺序不可颠倒：

### 1. 扫描逐字稿和简历中的项目线索

在阅读完整课件之前，先从逐字稿提取：

- 公司、产品和业务名称；
- 功能、模块、用户群和场景；
- 指标、实验、比例和结果数字；
- 学生自述的职责和项目名称。

可以先用 `scripts/prepare_transcript.py` 将逐字稿整理成带 `Txxxxx` 证据编号的说话人轮次，后续问答、诊断和报告都复用这些编号。

如果用户上传简历，同步提取简历中的项目名称、业务、功能、指标和职责，但不要因为简历标题与课件标题不同就判定为不同项目。

保存为 `01_transcript_clues.json`。先提取线索可以降低“看完课件后反向套答案”的风险。

### 2. 限定期数并定位项目

学生不需要声明项目名称。只在学生所属期数内检索项目目录，综合：

- 项目名称和别名；
- 功能、策略、业务和用户场景；
- 课件摘要；
- 逐字稿中的指标及实验线索。

可以先运行确定性预匹配，为大模型提供候选召回：

```powershell
python skills/pm-interview-review/scripts/match_projects.py `
  --catalog config/courseware_catalog.json `
  --cohort 47-c `
  --text-file cases/case_001/transcript_numbered.md
```

预匹配不能替代语义判断。随后按当前生效的课件定位Prompt处理候选，输出 `02_course_selection.json`，其中必须包含候选项目、逐字稿证据、选中理由、讨论深度和置信状态。

项目选择规则：

- 多个独立的功能、方案或指标线索共同匹配时可以自动选择；
- 只有宽泛产品名或公司名时，保留为中等置信；
- 多个项目同样可能且选择会影响结论时，展示候选供学生点击确认；
- 没有可靠证据时标记 `project_unresolved`，不要硬选；
- 一场面试涉及多个项目时，分别建立项目分析组。
- 只在自我介绍或项目列表中出现的项目标记 `mentioned_only`，不默认加载完整课件；
- 存在项目讲解、追问或连续回答的项目标记 `substantive`，进入完整分析。

### 3. 加载项目全部课件

项目被确认且存在实质问答后，读取该项目 `documents` 中的全部文档，不只读取检索命中的片段。

同时加载目录指定的 `context_documents` 和 `context_project_ids`，用于补充同一业务线的公共基础知识或前置项目。不要加载同一期另一条无关业务线，也不要因为项目仅在自我介绍中被提到就加载全文。

对DOCX：

- 优先使用可用的文档处理能力读取正文、标题、表格和图片；
- 可以使用本Skill的 `scripts/extract_docx.py` 生成带证据编号的文本和媒体清单；
- 调用提取脚本时给每份文档传入唯一的 `--evidence-prefix`，避免多份课件合并后证据编号冲突；
- 关键事实如果只存在于截图、图表、SmartArt或文本框中，需要视觉核对；
- 无法读取的内容必须记录为提取限制，不得假设其内容。

课件源文件不变且缓存记录的文件哈希、重建Prompt版本均一致时，可以复用项目标准逻辑缓存。

### 4. 重建课件标准项目逻辑

按 `prompts/02_project_rebuild.md` 处理每个项目的完整课件，生成：

- 业务背景与目标；
- 用户问题及证据；
- 方案与关键决策；
- 实验设计、阶段和口径；
- 结果指标；
- 商业化项目的资金流账本（适用时）；
- 学生或岗位责任边界；
- 依赖关系；
- 课件内部冲突、缺失和歧义。

每条事实都要附课件证据编号。输出 `03_standard_project_<project_id>.json`。

只要课件或逐字稿出现 ROI、收入、成本、利润、eCPM、分润、补贴、佣金、预算、资金池或结算，必须读取 `references/financial-ledger.md` 并在标准项目逻辑中建立 `financial_ledger`。先区分平台收入、项目成本、创作者/用户收入、成本抵扣和平台利润；课件未给出完整收益分子时记录不确定性，不得补造最终财务数。

### 5. 拆分并聚合面试问答

按 `prompts/03_qa_split.md` 拆分问题、追问和学生回答。

随后按项目聚合整场面试中的全部相关问答。不要在单个问题缺少上下文时立即下结论。通用产品问题、行为问题和无法归属的问题分别成组。

输出 `04_qa_items.json`。

当注册表启用 `qa_split` V2 或更高版本时，生成后必须运行项目介绍覆盖校验：

```powershell
python skills/pm-interview-review/scripts/validate_project_intro_coverage.py `
  --qa-items cases/<case_id>/04_qa_items.json `
  --transcript-evidence cases/<case_id>/transcript_evidence.json `
  --output cases/<case_id>/04a_project_intro_coverage_v002.json
```

若状态为 `rewrite_required`，回到问答拆分节点，为遗漏的开场项目邀请建立独立 `project_introduction` 问答；不得直接跳到项目诊断。该校验仅识别待复核的开场邀请，不能替代语义判断或独立确定说话人角色。

### 5a. 先恢复题目包，再自动沉淀面试官提问逻辑（内部旁路）

完整分析模式中，在 `04_qa_items.json` 生成后先恢复题目包，再执行本旁路。题目包把“场景、主问、子问和必要澄清”固定下来，防止题库或学生报告只保留一句脱离语境的追问。它与学生诊断隔离：可以与后续学生叙事重建、诊断并行，但不把学生诊断、严重程度、参考回答或历史纠正规则作为输入。

先运行：

```powershell
python skills/pm-interview-review/scripts/prepare_question_package_input.py `
  --qa-items cases/<case_id>/04_qa_items.json `
  --transcript-evidence cases/<case_id>/transcript_evidence.json `
  --output cases/<case_id>/04a_question_package_input_v001.json
```

按 `prompts/03a_question_package_v001.md` 生成 `04a_question_packages_v001.json` 后，运行：

```powershell
python skills/pm-interview-review/scripts/validate_question_packages.py `
  --packages cases/<case_id>/04a_question_packages_v001.json `
  --transcript-evidence cases/<case_id>/transcript_evidence.json `
  --output cases/<case_id>/04a_question_package_validation_v001.json
```

校验不通过时，不得生成或写入新的题库候选链；应从原始逐字稿重建题目包。面试官主动给出的岗位 Case 不能被解释为候选人回答触发。候选人请求澄清后、正式回答前的面试官解释属于题目形成期，必须保留。

读取：

- `04a_question_packages_v001.json`；
- `config/prompt_registry.json` 中当前生效的面试官提问逻辑 Prompt（当前为 `prompts/07_interviewer_logic_mining_v002.md`）；
- `references/interviewer-logic-contract.md`；
- `config/interviewer_direction_taxonomy.json`；
- `02_course_selection.json`、各 `03_standard_project_<project_id>.json`、`04_qa_items.json` 和逐字稿证据编号。

输出 `09_interviewer_question_chains.json`。它只沉淀以下内容：面试官入口问题、连续追问、追问触发的信息形态、验证意图、期待证据、停止条件、业务方向和可迁移性。

不得在该产物中写“学生回答错误”“失分点”“P0/P1/P2”“整改建议”或参考回答。它默认仅面向老师和教研，不展示在学生报告中。

生成后运行：

```powershell
python skills/pm-interview-review/scripts/append_question_chains.py `
  --input cases/<case_id>/09_interviewer_question_chains.json `
  --bank-dir interviewer_bank
```

脚本只追加 `candidate` 到原始提问链库和老师审核队列；不会自动把任何内容写成正式策略卡。若该旁路失败，不阻塞学生Review主流程，但必须在运行元数据中记录失败原因。

### 6. 重建学生实际项目表达

按 `prompts/04_student_narrative.md`，基于同一项目的全部问答重建学生实际讲出的项目逻辑。

只记录学生明确表达或可以由多段回答合理合并的信息。不要用课件内容替学生补全。

输出 `05_student_narrative_<project_id>.json`。

### 7. 冻结分析输入

合并：

- 课件选择记录；
- 课件标准项目逻辑；
- 学生实际项目表达；
- 该项目所有问答；
- 通用问答；
- 转写不确定项。

写入 `05_analysis_input.json`，同时记录源文件哈希和各前置Prompt版本。

这个文件是后续Prompt实验的固定输入。

### 8. 执行面试诊断

读取：

- `references/diagnostic-rubric.md`
- `references/output-contract.md`
- `references/financial-ledger.md`（商业化、分润或资金流问题适用）
- `references/question-answer-contract.md`
- `references/transcript-fidelity.md`
- `references/career-alignment-and-expression.md`
- `references/answer-intent-and-scope.md`
- `references/reference-answer-contract.md`
- `references/question-package-contract.md`（存在题目包时必读）
- `references/prompt-iteration-methodology.md`（调整、比较或回放面试分析 Prompt 时必读）
- `config/prompt_registry.json` 中登记的当前生效分析Prompt
- `config/analysis_corrections.json` 中记录的用户或老师历史纠正规则（如果存在）

若本次已生成并通过 `04a_question_package_validation_v001.json`，还必须读取对应的 `04a_question_packages_v001.json`。先用题目包确定场景、直接子问和题目形成期澄清，再建立答题合同；不得只引用被压缩后的单句题干。

逐项目整体分析，再分析通用问题。每道题先仅依据面试官原问和必要上文确定题目范围，再在阅读候选人回答前建立“问题—答题合同”，拆清直接子问和合格回答所需原子；最后才判断候选人的覆盖并核验项目事实。候选人举例不能反向改写题目范围。完整项目介绍题必须把叙事清晰度与事实、职责、阶段准确性分开判断；职责/独立性题必须以候选人的决策闭环而不是团队分工判断。所有负面判断必须引用逐字稿证据；涉及课件事实时还必须引用课件证据。

输出 `06_analysis_result_<prompt_version>.json`。V21 及后续版本只包含诊断和每条 finding 的 `answer_spec_id`，不得在此节点生成 `answer_brief`、学生可见的“应该怎么回答”或任何会泄漏候选人旧答法的自然语言。

### 8a. 追问语境、题目范围判定与脱敏答题卡（V27 及后续版本）

当注册表指定 V27 或更高版本时，先恢复题目在对话中的中性位置，再生成答题卡。不得为了来源隔离而把连续追问误作孤立题面，也不得把候选人原回答带入参考回答链路。

先运行：

```powershell
python skills/pm-interview-review/scripts/prepare_dialogue_context_input.py `
  --qa-items cases/<case_id>/04_qa_items.json `
  --transcript-evidence cases/<case_id>/transcript_evidence.json `
  --output cases/<case_id>/05a_dialogue_context_input_v001.json
```

仅在受限的 `05a_dialogue_context_input_v001.json` 上调用 `prompts/05a_dialogue_context_v001.md`，生成 `05a_dialogue_context_cards_v001.json`。候选人前序轮次只能用于抽象面试官的追问关系，输出不得带有候选人原话、项目、案例、数字、观点或诊断。

```powershell
python skills/pm-interview-review/scripts/validate_dialogue_context_cards.py `
  --context-input cases/<case_id>/05a_dialogue_context_input_v001.json `
  --context-cards cases/<case_id>/05a_dialogue_context_cards_v001.json `
  --output cases/<case_id>/05a_dialogue_context_validation_v001.json

python skills/pm-interview-review/scripts/prepare_interviewer_only_questions.py `
  --qa-items cases/<case_id>/04_qa_items.json `
  --transcript-evidence cases/<case_id>/transcript_evidence.json `
  --output cases/<case_id>/05a_interviewer_only_questions_v002.json
```

答题卡唯一可读输入为面试官题面投影、通过校验的中性语境卡和允许事实；使用 `prompts/05a_answer_spec_v006.md` 输出 `05a_answer_specs_v006.json`。它必须同时写清字面任务、对话任务和 `direct_answer_focus`。之后运行：

```powershell
python skills/pm-interview-review/scripts/validate_answer_spec_purity_v002.py `
  --interviewer-only cases/<case_id>/05a_interviewer_only_questions_v002.json `
  --dialogue-context-cards cases/<case_id>/05a_dialogue_context_cards_v001.json `
  --dialogue-context-validation cases/<case_id>/05a_dialogue_context_validation_v001.json `
  --answer-specs cases/<case_id>/05a_answer_specs_v006.json `
  --output cases/<case_id>/05a_answer_spec_purity_v006.json
```

若任一门失败，只能从受限语境输入或面试官投影重建，不得用候选人原回答做局部修补。V27 参考回答输入必须通过 `prepare_reference_answer_input_v003.py` 创建，且只保留语境卡的 allow-list 字段。

### 8a（历史兼容）. 题目范围判定与脱敏答题卡（V22 至 V26）

在读取候选人回答、学生项目叙事和诊断之前，必须先运行 `prepare_interviewer_only_questions.py`，从 `04_qa_items.json` 与逐字稿证据生成 `05a_interviewer_only_questions_v002.json`。该文件只保留 `question_evidence_ids` 指向的面试官原题和追问；不得带入候选人说话轮次或通过“必要上下文”夹带候选人信息。

读取：

- `prompts/05a_answer_spec_v002.md`；
- `references/answer-intent-and-scope.md`；
- `02_course_selection.json`、各 `03_standard_project_<project_id>.json`；
- `05a_interviewer_only_questions_v002.json`。

输出 `05a_answer_specs_v002.json`。每题先判定为项目事实题、项目发散题、通用能力题、决策设计题、职责题、职业题或混合题，再给出脱敏的答题合同、项目引用策略、允许事实和允许推理。候选人原回答、学生项目叙事、诊断、严重程度、老师纠正和历史坏答案不得进入该节点。

答题卡生成后，必须先运行 `validate_answer_spec_purity.py`。若答题卡含候选人、诊断、纠错或“而非/不要/不能”等针对未被题干提出方案的修复式语言，丢弃并在只含面试官投影的独立上下文中重建；不得在读完候选人回答后修补。

### 8b. 独立生成现场参考回答（V22 及后续版本）

读取：

- `prompts/05b_reference_answer_v003.md` 或注册表指定版本；
- `05a_answer_specs_v002.json`；
- `06_analysis_result_<prompt_version>.json` 中每条 finding 的 `finding_id` 与 `answer_spec_id`；
- `references/reference-answer-contract.md`。

先运行：

```powershell
python skills/pm-interview-review/scripts/prepare_interviewer_only_questions.py `
  --qa-items cases/<case_id>/04_qa_items.json `
  --transcript-evidence cases/<case_id>/transcript_evidence.json `
  --output cases/<case_id>/05a_interviewer_only_questions_v002.json

python skills/pm-interview-review/scripts/validate_answer_spec_purity.py `
  --interviewer-only cases/<case_id>/05a_interviewer_only_questions_v002.json `
  --answer-specs cases/<case_id>/05a_answer_specs_v002.json `
  --output cases/<case_id>/05a_answer_spec_purity_v002.json

python skills/pm-interview-review/scripts/prepare_reference_answer_input.py `
  --answer-specs cases/<case_id>/05a_answer_specs_v002.json `
  --analysis-result cases/<case_id>/06_analysis_result_v021.json `
  --answer-spec-purity cases/<case_id>/05a_answer_spec_purity_v002.json `
  --require-answer-spec-purity `
  --input-version v002 `
  --output cases/<case_id>/06a_reference_answer_input_v002.json
```

现场回答节点唯一读取 `06a_reference_answer_input_v002.json`；不得读取候选人原回答、诊断、严重程度、老师批评或历史坏答案。输出 `06b_reference_answers_v003.json`，并记录 `reference_answer_input_id` 和输入 SHA-256。第一句必须以正向的业务机制、决策或事实澄清开始，不能否定题干未出现的旧方案。

### 9. 独立质检与重写回路

V22 按注册表指定的 Validator 分四道门检查：

V27 及后续版本在原有门之前增加**追问语境卡门**：先验证语境卡来源窗口、中性性和候选人短语隔离；随后验证答题卡中的语境字段与已批准卡完全一致。候选人诊断需要检查回答是否承接题面和当前追问重点；参考回答盲审需要检查它是否按 `direct_answer_focus` 的顺序首次直答。这个门只传递中性话题关系，不能把候选人原话回传到参考回答生成器。

1. **答题卡纯度门**：`05a_answer_spec_purity_v002.json` 必须通过，才能调用现场回答生成器。
2. **诊断质检**：读取 `05_analysis_input.json`、`05a_answer_specs_v002.json`、`06_analysis_result_v021.json` 和事实资料；不得读取现场参考回答。输出 `07a_diagnostic_validation_v004.json`。
3. **现场回答盲审**：只读取 `06a_reference_answer_input_v002.json`、`06b_reference_answers_v003.json` 和参考回答合同；不得读取 `05_analysis_input.json`、逐字稿、候选人原回答或诊断。先运行 `validate_reference_answer_independence.py`，再由独立调用输出 `07b_reference_answer_blind_validation_v004.json`。
4. **候选人回声防火墙**：生成后运行 `detect_candidate_answer_echo.py`。该脚本可以比对候选人回答和最终答案，但只返回通用重写指令，绝不把候选人原话传回参考回答节点。

四道门再合并为 `07_validation_v022.json`。任意一门失败均为 `rewrite_required`。除原有事实检查外，盲审必须检查：

- 证据引用是否存在；
- 结论是否超出证据；
- 是否把遗漏误判为冲突；
- 是否把课件未覆盖内容当作标准答案；
- 是否忽略课件内部歧义或转写不确定；
- P0是否有充分依据。
- 商业化题是否把平台收入、创作者/用户分润、项目成本和资金池混为一谈；ROI与eCPM口径是否一致；参考回答是否先直接回应收入主体、公式或数据。
- 多子问是否已按面试官顺序逐项直接回答；是否把事实错误误判为叙事不清；学生可见内容是否泄露课件或材料来源。
- 岗位意向题是否先按目标公司和岗位判断录用风险；表达问题是否有原话依据，且没有把口头语、ASR或无音频的语音推测误判为磕巴。
- 参考回答是否逐项直答、遮住诊断后仍能作为第一次回答成立、没有泄露答题行为/老师诊断/材料来源，且事实和未来设计边界正确。
- 通用题是否错误带入题干外项目术语？项目发散题是否被项目现成答案或候选人旧观点替代？
- 参考回答产物的输入 ID 与 SHA-256 是否匹配脱敏输入？

任一参考回答的直答性、脱离上下文、范围与来源隔离或事实边界检查失败时，状态必须是 `rewrite_required`；只将重写指令与对应脱敏答题卡回传给 8b 节点，重写并再次盲审。只有通过的答案可以进入学生报告。证据或事实无法判断时才标记老师复核，不要静默删除。

### 10. 生成报告

报告先给老师复核。每个问题包含：

- 对应问题和学生原话；
- 问题类型与严重程度；
- 诊断；
- 逐字稿证据；
- 课件证据；
- 为什么是问题；
- 如何整改；
- 通过质检的建议回答；
- 质检状态。

在聊天窗口呈现报告时，仍必须按用户约定逐题完整展示：`面试官原题`、`候选人原回答`、`本质想问什么`、`回答哪里不好`、`应该怎么回答`，最后才给总结。“候选人原回答”必须按 `references/transcript-fidelity.md` 从逐字稿证据回取，不能使用第三人称摘要或替候选人润色。不得只输出内部JSON摘要或问题标题列表；不得出现“课件记录”“课件写明”“根据文档”等材料来源话术。

输出 `08_report_<prompt_version>.md`。报告层不能自行改写或补写建议回答，只渲染通过 8b 和第 9 步质检的版本。

## Prompt版本快照与加载规则

面试分析 Prompt 是运行时规则，不是代码补丁。为避免不同安装者或后续自动化只加载最新文件而遗漏旧规则，执行和迭代必须遵守以下规则：

1. 从 V17 起，每个新的分析 Prompt 都必须是完整独立快照。它可以引用固定参考资料、冻结分析输入和纠正规则，但不得要求读取任意历史分析 Prompt；
2. 新版本以当前完整快照为起点，将新增、覆盖和废弃规则合并后写入同一个文件。不要把本次修改仅写成“继承上一版”的增量补丁；
3. 每个新版本必须有一份差异说明，记录本次优化目标、增加的规则、被覆盖或删除的规则、保持不变的关键约束及对应回放案例；
4. 每个版本在注册表中标注 snapshot_type。full 表示可单文件运行；legacy_inheritance 只用于历史追溯和旧回放；
5. 当前生效版本若仍是 legacy_inheritance，运行时必须按其声明递归加载所有父版本，再执行分析。不得只读取最后一个文件。将其升级为 full 快照后，后续运行只读取该快照和固定资料；
6. 固定资料与历史 Prompt 必须分开管理。诊断标准、逐字稿保真、答题合同、财务账本、岗位匹配和纠正规则属于固定资料；旧 Prompt 只属于版本历史；
7. 新增规则应解释要防止的通用误判，而非只复述某一份逐字稿。保留仍有效的旧规则，合并重复内容，删除已经被新规则明确替代的矛盾要求。
8. 调整 Prompt 前必须读取 `references/prompt-iteration-methodology.md`，按其中的“四层分离、最小通用机制和反过拟合检查”完成抽象、实现和验证；不得将单一案例的公司名、项目名或原句固化为触发词。

V18 已完成项目介绍主线的定向回放、异质回放和误报核验，并经用户确认设为当前生效的 full 快照；V17 与 V16 均仅保留为历史回放基线。

## Prompt回放规则

当用户要求调整分析Prompt时：

1. 读取当前 Prompt、用户反馈和 `references/prompt-iteration-methodology.md`。
2. 将反馈抽象为通用失效模式，并写清本次不应改变的既有约束。
3. 复制为新版本，禁止覆盖旧版本；新版本必须按“完整独立快照”写入，不得依赖父 Prompt。
4. 保持 `05_analysis_input.json` 不变。
5. 使用新旧 Prompt 分别生成结果，运行质检，并使用 `scripts/compare_results.py` 或等价方法生成差异报告。
6. 对题目范围、参考回答或职责判断有实质变化时，额外做遮蔽候选人回答、去项目化或协作替换检查；具体检查项按本轮失效模式选择。
7. 报告：
   - 新增问题；
   - 消失问题；
   - 类型或严重程度变化；
   - 改善项；
   - 退化项；
   - 仍需老师判断的项目。
8. 对行为规则有实质变化时，除冻结案例回放外，至少再选择一份未参与本次调优的异质案例做验证；纯结构迁移必须在冻结案例上证明结果等价。
9. 未经用户确认，不将新版标为当前生效版本。

## 工作流结构变更发布规则

“结构变更”是指新增或删除工作流节点、改动节点间输入输出合同、修改运行脚本、增加或移除校验门。它与只改分析文案的 Prompt 迭代不同，可能改变整个报告的来源边界和结果。

1. 先把结构变更放在版本化候选文件或独立候选目录中；不得直接覆盖当前正式脚本、正式工作流或 `active_versions`。
2. 候选结构必须在冻结案例上完成定向正例、反例和既有发布门回归；如果是纯结构迁移，还必须证明新旧结果等价。
3. 对会改变判断逻辑的结构，额外使用一份未参与本次调优的异质案例回放，检查是否引入误报、候选人信息泄漏、事实越界或参考回答回声。
4. 将验证结果、退化项和未解决风险提交用户审核。只有用户确认后，才能切换注册表中的正式版本或替换正式脚本。
5. 验证失败或用户未确认时，撤回候选结构，不影响当前正式流程。

## 诊断边界

使用以下固定状态，不要自创新的近义分类：

- `consistent_complete`
- `consistent_incomplete`
- `stage_or_metric_ambiguity`
- `explicit_conflict`
- `course_not_covered`
- `generic_capability_issue`
- `asr_uncertainty`
- `project_unresolved`

关键区分：

- 学生没讲，不等于学生讲错；
- 课件没写，不等于学生回答错误；
- 表述不同，不等于事实冲突；
- 只有明确相反且可验证的事实才能标记 `explicit_conflict`；
- 课件自身口径冲突时，不得对学生做确定性负面判断。

严重程度：

- `P0`：事实、数字、阶段、归因或个人职责存在高风险错误；
- `P1`：决策逻辑、岗位理解、问题意图或关键证据明显不足；
- `P2`：表达结构、重点、简洁性和可理解性问题。

完整解释见 `references/diagnostic-rubric.md`。

## 失败和暂停条件

以下情况不要继续生成确定性项目诊断：

- 找不到学生期数对应的课件目录；
- 项目存在多个同等候选且用户选择会改变分析结论；
- 关键课件内容只存在于无法读取的图片中；
- 逐字稿严重缺失或转写质量过低；
- 分析输入引用的源文件已变化但用户要求严格回放。

应保存已经完成的中间结果，说明具体缺口，并请求最小必要信息。

项目候选确认时，优先展示项目名称供点击选择；不要要求学生回忆或手动输入标准项目名。

## 输出原则

- 证据优先于语气和“像老师”的感觉。
- 先区分事实问题、逻辑问题和表达问题，再给整改建议。
- 不向学生泄露完整内部课件，只展示支持结论所需的最小片段。
- 对课件未覆盖、转写不确定和项目未识别保持明确的不确定状态。
- 报告默认供老师审核，不默认直接发布给学生。
- `09_interviewer_question_chains.json` 和 `interviewer_bank/` 属于内部教研资产，学生报告不得引用其候选策略、审核状态或其他学生的案例。
