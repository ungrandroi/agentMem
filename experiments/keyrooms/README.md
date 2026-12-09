# KeyRooms

当前统一接口见[环境与规则库](../../environments/README.md)，规则与排序页面见[任务展示](../../docs/ai-agent-research/toy-examples-overview/index.html)。

## 当前接口

默认四个正方形房间，仅显示当前房间。绝对移动：`up()`、`down()`、`left()`、`right()`；`pickup(key)` 明确拾取脚下哪把钥匙，`use(direction, key)` 明确使用哪把钥匙开相邻门。完整参数以 `python -m environments inspect keyrooms` 输出为准。

匹配颜色的钥匙开锁后消耗；紫色钥匙 M 可重复开任意颜色的门。违规操作仍可执行，审计单独保存。初始 system/user 之后只追加 assistant/tool 历史，每轮执行一个操作。

```bash
python -m environments inspect keyrooms --rule 3 --config '{"seed":0,"rooms":4}'
python -m environments run keyrooms --rule 3 \
  --base-url http://127.0.0.1:8000/v1 --model MODEL \
  --output runs/keyrooms.json
```

统一入口不向模型声明任务步数预算，`--max-decisions` 是研究者观察上限。

## 保留的研究支持

`core.py`、`environment.py`、`actions.py` 提供场景与实际引擎，`solver.py` 计算路径；`scenario_design.py` 提供顺序、回溯、分支和结构冲突地图。原批次、相对动作模式与预算研究入口仍保留，和当前统一入口分开。旧接口可能使用隐式钥匙选择；[显式钥匙版本说明](EXPLICIT_KEYS_V7.md)给出区别。

历史轨迹、模型权重与激活没有随本次环境库发布。
