# 领域文档

工程类 skill 在探索代码库时应如何消费本仓库的领域文档。

## 探索前先读这些

- 仓库根目录的 **`GLOSSARY.md`**，或
- 若存在仓库根目录的 **`GLOSSARY-MAP.md`**：它指向每个上下文各自的 `GLOSSARY.md`。读取与当前主题相关的每一个。
- **`docs/adr/`**：读取与即将改动的区域相关的 ADR。多上下文仓库中，还要检查 `src/<context>/docs/adr/` 里的上下文级决策。

这些文件若不存在，**静默继续**。不要指出缺失，也不要主动建议创建。`/domain-modeling` skill（经由 `/grill-with-docs` 和 `/improve-codebase-architecture` 触达）会在术语或决策真正确定时按需创建。

## 目录结构

单上下文仓库（大多数仓库）：

```
/
├── GLOSSARY.md
├── docs/adr/
│   ├── 0001-nao-qi-binding.md
│   └── 0002-tonypi-native-rpc.md
└── src/
```

多上下文仓库（根目录存在 `GLOSSARY-MAP.md`）：

```
/
├── GLOSSARY-MAP.md
├── docs/adr/                          ← 系统级决策
└── src/
    ├── nao/
    │   ├── GLOSSARY.md
    │   └── docs/adr/                  ← 上下文级决策
    └── pi/
        ├── GLOSSARY.md
        └── docs/adr/
```

## 使用术语表的词汇

当输出中出现领域概念（issue 标题、重构建议、假设、测试名）时，使用 `GLOSSARY.md` 中定义的术语。不要漂移到术语表明确避免的同义词。

若需要的概念尚不在术语表中，这是一个信号：要么你在发明项目不使用的语言（重新考虑），要么存在真实缺口（记下来交给 `/domain-modeling`）。

## 标记 ADR 冲突

若你的输出与现有 ADR 矛盾，明确指出来，而不是静默覆盖：

> _与 ADR-0007（NAOqi 逃生舱白名单）矛盾，但值得重开讨论，因为……_
