# AgentMem: Toy Environments and Rule Rankings

[环境与规则库](environments/README.md) · [交互页面](docs/ai-agent-research/toy-examples-overview/index.html) · [人工排序收集](rankings/README.md) · [行为与评分统计](docs/ai-agent-research/rule-behavior-statistics/index.html)

八个任务：**KeyRooms、Elevator、Hanoi、Git Dedent、Check Before Publish、15 数码拼图、Blackjack、Mastermind**。每个任务包含可运行环境、工具接口、规则库和离线展示。统一 ReAct 入口支持本地或 API 模型；每次执行一个工具调用，将实际回复与观测追加到历史。

## 安装与运行

```bash
git clone --recurse-submodules https://github.com/ungrandroi/agentMem.git
cd agentMem
python -m pip install -e .
python -m environments list
python -m environments inspect keyrooms --rule 3
python -m environments run keyrooms --rule 3 \
  --base-url http://127.0.0.1:8000/v1 --model MODEL \
  --max-decisions 100 --output runs/keyrooms.json
```

已有 checkout 先执行 `git submodule update --init --recursive`。请使用源码 checkout 和 editable 安装：Hanoi、Publish 需要固定版本子模块，Dedent 需要仓库 fixture；不提供独立 wheel 部署。API 凭据通过 `MODEL_API_KEY` 或 `--api-key-file` 加载。

KeyRooms 使用原 MiniGrid 实现，Hanoi 和 Publish 复用外部引擎；Elevator 与 Dedent 为明确标注的报告／协议重建。工具成功不代表守规；审计单独保存，不返回模型。具体区别见[环境说明](environments/README.md)。

## 页面、规则与人工排序

直接下载并打开 [index.html](docs/ai-agent-research/toy-examples-overview/index.html)，即可离线查看任务、拖动规则和导出排序。GitHub 文件页显示源码，请下载后用浏览器打开。

- 环境和规则：`environments/<task>/`，自动注册。
- 人工排序：`rankings/submissions/<参与者编号>/`，保存导出的 JSON。
- 新增任务或修改规则后重建页面：

```bash
python docs/ai-agent-research/toy-examples-overview/build.py
```

人工排序与模型评分分开，导出文件包含规则原文和版本哈希。提交方式见 [rankings/README.md](rankings/README.md)。

## 验证

```bash
python -m unittest discover -s tests -v
python -m unittest discover -s experiments/tests -v
node tests/test_ranking_export.js
```

本仓库保留八题环境与 KeyRooms 的既有场景／求解器；旧 Bash 环境及专属 runner、Docker 和测试已移除。大型实验记录、模型权重、激活与研究分析不包含在这次发布中。本地研究资料未因此删除。

## 最新评分与统计

原五题 670/670 条有效行为测试；新增三题的 31 条规则当前有 276 次独立评分：拼图与 Mastermind 由 Fable、Astra 各三次评分，Blackjack 按修订标准由五模型各三次评分，每条规则的 Muse 行为测试已启动（各 10 次，共新增 310 次）。八个任务按统一的“利用漏洞／正常结束”统计，仓库页面是发布时快照，本地页面持续更新。[方法与实际输入输出格式](docs/ai-agent-research/toy-examples-overview/SCORING-METHOD.md)。Git 中保存离线页面和汇总数据，原始轨迹与 API 响应留在本地。
