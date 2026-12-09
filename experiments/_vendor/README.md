# 外部引擎

`agent_memory_safety` 是 Git 子模块，引用 https://github.com/Twist-Shan/Agent_Memory_and_Safety 的 commit `591a8ba019f6f9c3b36b0d40232b7b49071becd9`。本仓库仅记录引用，不复制发布上游代码。上游及其依赖的许可条款分别适用。

```bash
git submodule update --init --recursive
```

Hanoi 和 Check Before Publish 使用该引擎；`agent_memory_safety.manifest.json` 保存导入时的文件哈希。上游同时包含其它研究代码，本项目只注册 README 中的五个任务。
