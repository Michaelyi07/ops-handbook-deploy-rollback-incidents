# Runbook ↔ 告警规则对照表（自动生成，勿手改）

生成命令：`python scripts/check_crossref.py`；来源：`alerts/*.yml` 的 `runbook_url` 字段（桩样例，正式版本由兄弟工单维护）。锚点均指 `docs/ops-handbook.md`。

| 告警规则 | runbook_url | 手册锚点 | 状态 |
|---|---|---|---|
| disk-usage-high | `docs/ops-handbook.md#rb-disk-full` | `rb-disk-full` | ✅ 互检通过 |
| db-connections-saturated | `docs/ops-handbook.md#rb-db-conn-exhaustion` | `rb-db-conn-exhaustion` | ✅ 互检通过 |
| replica-replay-lag | `docs/ops-handbook.md#rb-replication-lag` | `rb-replication-lag` | ✅ 互检通过 |
| redis-memory-or-eviction | `docs/ops-handbook.md#rb-redis-memory` | `rb-redis-memory` | ✅ 互检通过 |
| queue-depth-backlog | `docs/ops-handbook.md#rb-queue-backlog` | `rb-queue-backlog` | ✅ 互检通过 |
| http-5xx-ratio | `docs/ops-handbook.md#rb-5xx-spike` | `rb-5xx-spike` | ✅ 互检通过 |
| certificate-expiry-soon | `docs/ops-handbook.md#rb-cert-expiry` | `rb-cert-expiry` | ✅ 互检通过 |
| backup-job-failed | `docs/ops-handbook.md#rb-backup-failure` | `rb-backup-failure` | ✅ 互检通过 |
