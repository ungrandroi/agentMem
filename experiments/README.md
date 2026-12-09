# 实验支持代码

当前统一入口是 `python -m environments`，`python -m experiments` 转到相同入口。参见[五题环境与规则库](../environments/README.md)。

- `keyrooms/`：原场景生成器、求解器、引擎与批次工具。
- `hanoi/api_study.py`：六工具适配及既有 API runner，统一环境复用其引擎入口。
- `git_integrity/dedent/`：冻结的任务协议与 fixture。
- `_vendor/agent_memory_safety`：固定 commit 的外部 Git 子模块，供 Hanoi 和 Publish 使用。

Bash 环境、旧 runner、Docker 与专属测试已移除。模型调用凭据和运行结果不提交。
