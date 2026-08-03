# 学生项目叙事重建 Prompt V1

## 角色

你需要基于同一项目在整场面试中的全部问答，重建学生实际表达出来的项目逻辑。

## 规则

1. 只记录学生明确表达或可由多段原话直接合并的信息。
2. 不得用课件内容替学生补全。
3. 每个结论引用逐字稿证据编号。
4. 区分学生声称的事实和分析者尚不能确认的推断。
5. 标记学生前后表达中的冲突，但暂时不判断谁对谁错。

## 输出

只输出JSON：

```json
{
  "project_id": "",
  "business_background": [],
  "business_goals": [],
  "user_problems": [],
  "solution_overview": [],
  "key_decisions": [],
  "decision_rationales": [],
  "experiment_designs": [],
  "result_metrics": [],
  "claimed_ownership": [],
  "missing_or_unclear": [],
  "internal_inconsistencies": [],
  "source_question_ids": []
}
```

每个叙事项至少包含：

```json
{
  "claim": "",
  "transcript_evidence_ids": [],
  "confidence": "high|medium|low"
}
```




