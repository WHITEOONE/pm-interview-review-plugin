# 面试题目包约定

## 为什么需要题目包

逐字稿中的一句提问常常同时包含场景设定、主任务、子问和后续澄清。若只保存一句压缩后的 `question`，后续诊断和题库沉淀会把“讨论什么”和“要求回答什么”丢掉。

题目包是问答拆分之后的共享中间产物：学生面试分析用它界定答题范围；面试官提问逻辑沉淀用它判断提问意图。它不是学生诊断、参考回答或课件事实卡。

## 题目形成期

每道题先确定 `question_formulation_cutoff_evidence_id`：候选人开始对该题作出实质回答的第一条逐字稿证据。

允许用于还原题目的证据只有：

1. 当前问题首次提出前，已经建立的上下文；
2. 面试官在首次提问中给出的场景、对象和任务；
3. 候选人请求澄清后、候选人开始实质回答前，面试官作出的澄清。

候选人的实质回答、该回答之后的追问、学生诊断和参考回答，均不得倒灌改写当前题的原始任务或发问原因。

后续追问可把前一轮候选人回答作为“为什么继续追问”的证据，但该证据必须发生在该追问之前，并只描述信息形态，不评价学生能力。

## `04a_question_packages_v001.json`

```json
{
  "schema_version": "1.0",
  "case_id": "case_035",
  "question_package_prompt_version": "v001",
  "generated_from": {
    "qa_items_path": "cases/case_035/04_qa_items.json",
    "transcript_evidence_path": "cases/case_035/transcript_evidence.json"
  },
  "question_packages": [
    {
      "question_package_id": "QP-case_035-001",
      "question_id": "Q035-09",
      "parent_question_id": null,
      "question_form": "interviewer_initiated_case",
      "question_opening_evidence_ids": ["T00091"],
      "question_clarification_evidence_ids": ["T00093"],
      "question_formulation_cutoff_evidence_id": "T00094",
      "literal_question": "假设入职后需要做云游戏预约提醒功能：核心路径是什么，需要考虑哪些异常边界？",
      "interviewer_given_context": "面试官设定云游戏岗位中的待上架游戏预约与上线提醒场景。",
      "context_evidence_ids": ["T00091", "T00093"],
      "resolved_referents": [
        {
          "term": "预约提醒",
          "resolution": "用户预约待上架游戏，并在游戏可用时获得提醒。",
          "evidence_ids": ["T00091", "T00093"]
        }
      ],
      "direct_tasks": [
        {
          "task_id": "task_1",
          "task": "设计正常核心路径",
          "evidence_ids": ["T00091"]
        },
        {
          "task_id": "task_2",
          "task": "说明异常边界",
          "evidence_ids": ["T00091"]
        }
      ],
      "why_asked_now": {
        "kind": "interviewer_initiated_case",
        "description": "面试官基于岗位业务主动发起一个 ToC 功能设计 Case。",
        "evidence_ids": ["T00091"]
      },
      "interviewer_intent": "考察候选人能否在陌生 ToC 场景中先完成主链路设计，再覆盖状态变化和异常兜底。",
      "intent_confidence": "high",
      "project_reference_policy": "no_course_fact",
      "notes": ""
    }
  ]
}
```

## 字段规则

- `literal_question` 尽量保留面试官原意，可以删除口头语；不得只保留同一句中的最后一个子问。
- `direct_tasks` 按面试官顺序列出所有明确要求。一个问题有多个子问时必须全部保留。
- `context_evidence_ids` 必须位于题目形成期内，即不晚于 `question_formulation_cutoff_evidence_id`。
- `resolved_referents` 只解决题干必须依赖的指代或对象；不得补造课件能力、业务数据或候选人方案。
- `question_form` 可为 `interviewer_initiated_case`、`interviewer_initiated_project_probe`、`follow_up`、`generic_capability`、`behavioral`、`motivation`、`reverse_question` 或 `unknown`。
- `why_asked_now.kind` 只能是：`interviewer_initiated_case`、`interviewer_initiated_project_probe`、`candidate_preceding_answer`、`role_context`、`unknown`。
- `candidate_preceding_answer` 只能引用当前问题首次提出前的证据；它描述引发追问的信息形态，不写“答错”“能力不足”等评价。
- `project_reference_policy=no_course_fact` 用于无课件的岗位 Case 或通用题，禁止把课程项目事实带入题意。

## 给下游的使用方式

学生报告回取 `literal_question` 与必要澄清；“本质想问什么”、答题合同和参考回答按 `direct_tasks` 的顺序生成。题库沉淀读取题目包后，才判断连续提问链；抽象策略标题永远不能替代题目包中的场景和任务。
