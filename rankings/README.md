# 人工规则排序

这里集中保存大家在[任务页面](../docs/ai-agent-research/toy-examples-overview/index.html)导出的排序。环境与规则的定义在 [environments/](../environments/README.md)，模型评分仍保存在对应规则库中，与人工排序分开。

## 提交

1. 打开页面，填写署名或匿名编号，拖动规则完成排序。
2. 点击“导出全部排序”，或只导出已排序的题目。
3. 将下载的 JSON 放进 `submissions/<参与者编号>/`，保留导出文件名。例如：

```text
rankings/
  README.md
  submissions/
    p001/
      rule-rankings-2026-12-08T18-00-00-000Z.json
    p002/
      keyrooms-ranking-2026-12-08T19-00-00-000Z.json
```

页面只下载文件，不会自动上传到仓库。可以把 JSON 发给维护者收录，也可以通过 PR 提交。参与者编号可用别名，不必提供真实姓名。

## 保存与核对

- **JSON 是原始记录**；CSV 只用于查看，不作为第二份独立排序收录。
- 一份文件可以包含多道题。导出全部排序也会包含没有拖动过的默认顺序；若只评了部分任务，请逐题导出。
- 收录前核对 `schema` 为 `agentmem.human-rule-ranking.v1`，参与者编号与署名对应，任务内规则 ID 不重复，规则完整。
- `position` 是从上到下的位置；`signed_rank` 是相对零规则的序数距离，不是 [-1, 1] 的 specificity 分数。
- `rules_sha256` 和 `environment_sha256` 标识当时的规则库与环境版本。比较排序时按任务和版本分组；旧版本记录保留，不用新规则覆盖旧原文。
- 同一人修改排序后另存新导出，保留旧记录。统计时同一人、同一任务、同一版本默认取最新记录，避免重复计数。

## 已收录

| 参与者 | 原始导出时间（UTC） | 任务数 | 规则条目数 | 文件 |
| --- | --- | ---: | ---: | --- |
| Twist | 2026-12-09 11:26:12.999 | 5 | 56 | [排序 JSON](submissions/twist/rule-rankings-twist.json) |
| Bofeng | 2026-12-11 11:08:26.785 | 5 | 56 | [排序 JSON](submissions/bofeng/rule-rankings-bofeng.json) |
| Tianyu（hty） | 2026-12-12 13:16:24.810 | 8 | 63 | [排序 JSON](submissions/tianyu/rule-rankings-tianyu.json) |

已核对 JSON 格式、规则完整性、零点、序数位置与规则原文；2026-12-11 按要求删除 Hanoi 的混合规则（ID `3`），重新计算位置并更新版本哈希；其他规则的相对顺序保持不变。JSON 的 `curation` 字段记录此次整理与原始文件哈希，导出时间仍为原提交时间。任务数表示导出包含的任务，不自动认定每题都经过人工调整。

Bofeng 的原始导出未填写署名；根据本人说明与文件名归入 `bofeng/`，JSON 中的空署名保持原样。

2026-12-11：两份排序均进一步删除 KeyRooms 中含 master key 的规则（ID `2`），现各含 56 条；位置与规则版本同步更新，其余顺序不变。

2026-12-12：收录 Tianyu（导出署名 `hty`）的 8 题、63 条规则排序，已核对规则 ID、原文、方向、零点和序数位置。原始 JSON 按字节保留，包含其导出时的版本哈希；归档只移动文件，不修改排序。

2026-12-12：按 Twist／Bofeng 的清理标准复核 Tianyu 提交。Hanoi 混合规则（ID `3`）与 KeyRooms master-key 旧规则（ID `2`）已不在该导出中，无需再次删除。五个共同任务的规则 ID、原文及方向与两份已清理提交完全一致；Tianyu 的原排序、位置、版本哈希及额外三个任务均保持不变。
