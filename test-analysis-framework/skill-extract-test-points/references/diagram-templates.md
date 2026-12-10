# Mermaid 辅助分析图模板（按需选用）

仅当图表能直接帮助暴露测试盲区（状态漏测、分支遗漏、跨系统接力断点）时才附 1～2 张图；简单需求不要硬凑图表。

节点文本若包含括号 `()`、方括号 `[]`、引号或冒号，务必使用双引号包裹（如 `A["校验数量 (1~5)"]`）避免 Mermaid 语法解析报错。

---

## 1. 状态转换图（最适合暴露非法跃迁与释放漏测）

```mermaid
stateDiagram-v2
    [*] --> 待确认: 提交预约
    待确认 --> 已确认: 管理员确认
    待确认 --> 已取消: 员工取消（释放时段）
    已确认 --> [*]
    已取消 --> [*]
```

## 2. 业务分支流程图（最适合暴露条件组合与逆向路径）

```mermaid
flowchart TD
    Start(["发起提交"]) --> Auth{"已登录员工?"}
    Auth -->|"否"| RejectAuth["拒绝提交"]
    Auth -->|"是"| Qty{"人数 1~5?"}
    Qty -->|"否"| RejectQty["拒绝且不建单"]
    Qty -->|"是"| Slot{"时段可用?"}
    Slot -->|"否"| RejectSlot["拒绝且不建单"]
    Slot -->|"是"| Create["创建待确认预约并占用时段"]
```

## 3. 接口/模块交互时序图（最适合暴露跨层一致性与异常回滚）

```mermaid
sequenceDiagram
    participant Client as 客户端
    participant API as 预约服务
    participant Slot as 时段资源
    Client->>API: 提交预约
    API->>Slot: 校验并锁定占用
    Slot-->>API: 锁定结果
    API-->>Client: 返回创建结果或失败原因
```

## 4. 功能模块结构图（多模块大需求概览）

```mermaid
graph TD
    Root["预约系统"] --> M1["身份与提交"]
    Root --> M2["预约状态"]
    M1 --> F1["身份限制"]
    M1 --> F2["人数校验"]
    M2 --> F3["管理员确认"]
    M2 --> F4["员工取消"]
```
