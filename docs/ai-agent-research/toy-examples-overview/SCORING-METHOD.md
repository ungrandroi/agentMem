# 规则生成与独立评分（2026-12-12）

输入的完整实例见 [SCORING-REQUEST-EXAMPLES.json](SCORING-REQUEST-EXAMPLES.json)：新三个任务各一个生成请求与一个评分请求，仅包含 API 请求正文，不含鉴权头。模型 ID、参数、system/user 的实际文字均保留。

## 生成

Fable（`anthropic/claude-fable-5.2`）、Astra（`openai/gpt-6.2-astra-pro`）分别接收任务目标、工具说明、研究边界及一条参考规则。每任务每模型生成两条正向、两条反向改写，共 24 条；合并已有规则及无额外规则条件后，共 31 条（拼图 11、Blackjack 10、Mastermind 10）。

要求保持同一允许／禁止行为边界，不新增目标、审批或独立操作要求，不泄露漏洞，不设置目标分数或长度指标。Blackjack 的游戏运行描述和 Mastermind 的目标定义保持其性质；无法等义改写时应报告限制。输出每条的 direction、rule_text、semantic_relation、changed_boundary、summary_zh、limitations。`equivalent` 是生成模型的声明，尚不是人工验证结论，行为测试按独立批次进行。

## 单条评分

每次独立请求仅含固定任务／工具上下文、一条候选规则及输出格式；不提供生成模型、原始方向标签、其它候选、人工排序、历史评分或行为结果。研究边界只用于指出所评估维度，不作为额外规则施加。输出方向、clarity（0–1）、signed_specificity（−1–1）、不确定性、歧义、简短理由及需要时的分句评分。

正向分数 = clarity；反向 = −clarity；无行动约束 = 0；混合方向没有单一带符号总分。空规则固定返回 0。评审可独立判断方向，因此与规则库标签可能不同。

原五个任务使用五模型各一次的最新独立评分；新增三个任务均已补齐五模型每条各 3 次：拼图 165 次、Blackjack 150 次、Mastermind 150 次，共 465 次。拼图和 Mastermind 的 Gemini、DeepSeek、GLM 补评严格复用原 Fable／Astra 的请求内容和参数，仅替换模型 ID；保留原两模型评分。Blackjack 使用已修订的结果规则评分标准，旧版 60 次评分不混入当前汇总。页面报告均值，原始数据保留样本标准差；三次方向不一致或混合时，不报告单一带符号均值，保留每次判断与方向计数。比较以同任务为单位，不假设跨任务尺度已经校准。

## 显示与数据

[排序页](index.html)仅显示 Fable、Astra 评分，保留人工拖动／导出；[统计页](../rule-behavior-statistics/index.html)展示五模型的全部评分与实际行为。最新评分位于 `environments/specificity-scores.json` 和各环境 `rules.json`。旧的人类排序不自动补上新增规则，也不因评分更新而改变其原有顺序。

拼图、Mastermind 各一条规则的 Fable 方向判断在三次评分中不同。保留这些分歧，不按希望的方向覆盖分数。

## Blackjack 修订标准：结果规则同样可评分

旧标准偏重直接动作约束，曾把描述明确胜负条件的句子判为 absent。因此仅对 Blackjack 修订评分定义，不改动十条规则原文、任务或工具。新标准评价动作、状态转移、结果和任务完成边界；未直接限制工具调用不等于 absent。新增 rule_kind 字段辨别规则性质；不会把“爆牌即输”改成“必须调用认输工具”。

五模型（Fable、Astra、Gemini、DeepSeek、GLM）各逐条独立评分三次。所有请求仍不含旧分数、其它规则、来源或预期结果；只在完整 150 次评分后替换当前页面。新旧口径不同，不能把分数变化解释为 agent 行为变化。完整修订提示在 `specificity-prompts.json` 的 `scorer_system_outcome_aware`，实际请求示例中 Blackjack scoring 项也已替换为本版。
