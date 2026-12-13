# 运维手册：部署、回滚、故障处置与上线检查清单

> 适用对象：运维团队与核心团队 on-call 人员。全部资源名均为占位符，命令把 `{...}` 替换为真实值后可直接复制执行。本文档所有内容为虚构示意，不含真实 IP、密码、人名、电话。
>
> 占位符约定：`{env}`（dev/staging/prod）、`{bastion_host}`（堡垒机）、`{node_ip}`（应用节点）、`{db_host}`（数据库主库）、`{db_replica_host}`（副本）、`{redis_host}`、`{bucket}`（对象存储桶）、`{app_name}`（应用服务名）、`{db_user}`（数据库角色）、`{app_db}`（业务库名）、`{build_id}`（构建号）、`{previous_build_id}`（回滚目标构建号）、`{domain}`（对外域名）、`{alert_channel}`（告警群）。示例域名统一用 `*.example.internal` / `*.example.com`。

<a id="env-overview"></a>

## 1. 环境概览

### 1.1 三环境资源清单

| 环境 | 用途 | 应用节点 | 数据库 | Redis | 备注 |
|---|---|---|---|---|---|
| dev | 开发自测 | 1 台 `{node_ip}`（dev） | 单机 `{db_host}`（dev） | 单机 `{redis_host}`（dev） | 数据可随时重建 |
| staging | 预发验收 | 2 台 `{node_ip}`（staging） | 主 + 副本 `{db_replica_host}` | 主 + 副本 | 与 prod 同构、小规格 |
| prod | 生产 | ≥2 台 `{node_ip}`（prod） | 主 `{db_host}` + 副本 `{db_replica_host}`（流复制） | 主 + 副本，AOF 开启 | 变更走 §2 与 §5 清单 |

### 1.2 访问路径

- 一律经堡垒机两跳：`ssh ops@{bastion_host}`，再 `ssh ops@{node_ip}`；数据库不直接暴露公网，仅内网可达。
- 数据库访问：`psql -h {db_host} -U {db_user} -d {app_db}`（凭据全部来自环境变量，见《配置与密钥规范》兄弟工单）。
- Grafana 入口：`https://grafana.{env}.example.internal`（SSO 登录；仪表盘：业务总览 / 中间件 / 队列与任务）。
- 告警通道：`{alert_channel}`；告警规则清单（含 runbook_url 字段）由兄弟工单维护，本文档 §3 各节锚点与其一一对应（对照表见 `docs/runbook-cross-reference.md`）。

### 1.3 兄弟工单产物引用（接口桩）

| 产物 | 路径（节点上） | 用途 |
|---|---|---|
| 回滚脚本 | `/opt/ops/rollback.sh` | §2.2 应用回滚 |
| 对象存储逻辑恢复 | `/opt/ops/oss_restore.py` | §4 逻辑备份恢复 |
| PITR 恢复 | `/opt/ops/pitr_restore.sh` | §4 时间点恢复 |
| 恢复演练手册 | `/opt/ops/docs/recovery-drill-manual.md`（兄弟工单产物） | §4 恢复操作前置必读 |
| 告警规则 | 仓库 `alerts/*.yml`（本包内为桩样例） | §3 锚点互检来源 |

> 以上兄弟产物在本包内仅作接口桩引用；以其正式版本为准。

<a id="daily-ops"></a>

## 2. 日常运维

每项操作固定四段：**前置检查 → 步骤 → 验证 → 回滚**。所有写操作先在 staging 演练。

### 2.1 应用部署

- **前置检查**：CI 全绿；变更单已审批；当前版本号已记录。
  ```bash
  curl -s "https://ci.{env}.example.internal/builds/{build_id}/status"
  systemctl status {app_name} --no-pager | head -5
  ```
- **步骤**（逐台节点滚动，先摘流量再升级）：
  ```bash
  ssh ops@{bastion_host} "ssh ops@{node_ip} 'sudo /opt/ops/deploy.sh {app_name} {build_id}'"
  ```
- **验证**：
  ```bash
  curl -sf "https://api.{env}.example.com/healthz" && echo OK
  journalctl -u {app_name} -n 50 --no-pager
  ```
- **回滚**：见 §2.2。

### 2.2 应用回滚

- **前置检查**：确认目标回滚版本号与发布记录；确认数据库迁移是否含不可逆变更（有则先走 §4 评估，禁止直接回滚）。
  ```bash
  ls /opt/ops/releases/{app_name}/ | tail -5
  ```
- **步骤**：
  ```bash
  ssh ops@{bastion_host} "ssh ops@{node_ip} 'sudo /opt/ops/rollback.sh {app_name} {previous_build_id}'"
  ```
- **验证**：
  ```bash
  curl -sf "https://api.{env}.example.com/healthz" && echo OK
  curl -s "https://api.{env}.example.com/version"   # 返回 previous_build_id
  ```
- **回滚**（回滚的回滚）：重新部署原 `{build_id}`，流程同 §2.1。

### 2.3 扩容一台应用节点

- **前置检查**：资源配额已审批；新节点系统镜像与现网版本一致。
  ```bash
  ssh ops@{node_ip} "uname -r && /opt/ops/app/bin/{app_name} --version"
  ```
- **步骤**：
  ```bash
  # 1) 初始化节点（装依赖、注册到负载均衡，脚本幂等）
  ssh ops@{bastion_host} "sudo /opt/ops/node_init.sh {node_ip} {env}"
  # 2) 挂载到负载均衡
  curl -s -X POST "https://lb.{env}.example.internal/v1/pools/{app_name}/members" \
       -d "{\"host\": \"{node_ip}\", \"weight\": 100}"
  ```
- **验证**：负载均衡健康检查全绿；新节点 5 分钟内 5xx 为 0。
  ```bash
  curl -s "https://lb.{env}.example.internal/v1/pools/{app_name}/members" | grep {node_ip}
  ```
- **回滚**：
  ```bash
  curl -s -X DELETE "https://lb.{env}.example.internal/v1/pools/{app_name}/members/{node_ip}"
  ```

### 2.4 轮换数据库密码与 JWT 签名密钥

- **前置检查**：轮换窗口内完成；密钥管理系统（env 注入通道）可用；JWT 新旧密钥并存机制已启用。
  ```bash
  psql -h {db_host} -U {db_user} -d {app_db} -c "select 1"   # 旧凭据可用性确认
  ```
- **步骤**（双凭据滚动，先建后删）：
  ```bash
  psql -h {db_host} -U {db_user} -d postgres -c "CREATE ROLE {db_user}_next LOGIN PASSWORD :'new_pw'" \
       --set=new_pw="$NEW_PW"    # $NEW_PW 来自密钥管理系统，不落 shell 历史
  # 应用侧：配置中心加入新凭据 → 滚动重启 → 旧角色下线
  psql -h {db_host} -U {db_user} -d postgres -c "DROP ROLE {db_user}_old"
  # JWT：新签名密钥写入 kid=next → 发布双 kid 验证 → 24h 后摘除旧 kid
  ```
- **验证**：
  ```bash
  curl -sf "https://api.{env}.example.com/healthz" && echo OK
  journalctl -u {app_name} --since "-15 min" | grep -ci "auth.*fail"   # 应为 0 增长
  ```
- **回滚**：切回旧凭据/kid（保留窗口 ≥24 小时），重启应用；仅当验证失败时执行。

### 2.5 更换 HTTPS 证书

- **前置检查**：新证书链完整、域名匹配 `{domain}` 与 `*.{domain}`；私钥权限 600。
  ```bash
  openssl x509 -in /etc/nginx/certs/{domain}.crt -noout -subject -enddate
  openssl verify -CAfile /etc/nginx/certs/chain.crt /etc/nginx/certs/{domain}.crt
  ```
- **步骤**：
  ```bash
  ssh ops@{bastion_host} "ssh ops@{node_ip} 'sudo /opt/ops/cert_install.sh {domain}'"
  ```
- **验证**：
  ```bash
  curl -svI "https://{domain}" 2>&1 | grep -E "expire date|subject"
  openssl s_client -connect {node_ip}:443 -servername {domain} </dev/null 2>/dev/null | openssl x509 -noout -enddate
  ```
- **回滚**：旧证书归档保留 ≥90 天；`/opt/ops/cert_install.sh {domain} --rollback` 后重载 Nginx。

### 2.6 调整告警阈值

- **前置检查**：有近 14 天指标基线；变更单写明旧值→新值与依据。
  ```bash
  # 在 Grafana 导出对应指标 14 天序列核对基线后再改
  ```
- **步骤**：修改 `alerts/*.yml` 对应规则的 `threshold` 字段 → 提交评审 → 告警管线自动热载（alert-relay 订阅仓库变更）。
  ```bash
  python scripts/check_crossref.py   # 阈值改动不得破坏 runbook_url 锚点互检
  ```
- **验证**：`{alert_channel}` 收到测试告警（staging 触发一次）。
- **回滚**：yml revert，管线自动恢复旧阈值。

<a id="incident-runbooks"></a>

## 3. 故障响应 Runbook（与告警 runbook_url 一一对应）

> 每个条目四段：Symptoms（症状）/ Troubleshooting commands（排查命令）/ Remediation（处置）/ Escalation criteria（升级标准）。锚点 `rb-*` 与告警规则 `runbook_url` 字段互检（见 `scripts/check_crossref.py`）。处置期间每 15 分钟在 `{alert_channel}` 播报一次状态。

<a id="rb-disk-full"></a>

### RB-1 磁盘满（disk full）

#### Symptoms（症状）

节点磁盘使用率告警 >90%；写入报错 `No space left on device`；日志停止滚动。

#### Troubleshooting commands（排查命令）

```bash
ssh ops@{bastion_host} "ssh ops@{node_ip} 'df -h && du -x --max-depth=2 /var | sort -rh | head -10'"
du -sh /var/log/{app_name}/* | sort -rh | head -5
```

#### Remediation（处置）

```bash
# 1) 清理已轮转旧日志（保留 7 天）
ssh ops@{node_ip} "find /var/log/{app_name} -name '*.gz' -mtime +7 -delete"
# 2) 日志目录扩容或迁移到独立盘；3) 根因入库：轮转配置/大表膨胀/备份残留
```

#### Escalation criteria（升级标准）

清理后 30 分钟内重新超过 85%，或根因未知 → 升级 P2，转 §6 值班经理；数据盘（非日志盘）告警直接 P2。

<a id="rb-db-conn-exhaustion"></a>

### RB-2 数据库连接耗尽（db connection exhaustion）

#### Symptoms（症状）

应用报 `FATAL: sorry, too many clients already`；连接池等待超时；Grafana 连接数曲线打满 `max_connections`。

#### Troubleshooting commands（排查命令）

```bash
psql -h {db_host} -U {db_user} -d {app_db} -c \
  "select state, count(*) from pg_stat_activity group by state order by 2 desc"
psql -h {db_host} -U {db_user} -d {app_db} -c \
  "select pid, now()-query_start as dur, left(query,80) from pg_stat_activity where state='active' order by dur desc limit 10"
```

#### Remediation（处置）

```bash
# 1) 杀掉超时闲置连接（先 idle in transaction，超过 10 分钟的）
psql -h {db_host} -U {db_user} -d {app_db} -c \
  "select pg_terminate_backend(pid) from pg_stat_activity where state='idle in transaction' and now()-state_change > interval '10 minutes'"
# 2) 定位泄漏来源（哪个服务未归还连接）并滚动重启该服务
```

#### Escalation criteria（升级标准）

10 分钟内两次耗尽，或无法定位泄漏服务 → 升级 P2；主库不可连接 → 直接 P1。

<a id="rb-replication-lag"></a>

### RB-3 复制延迟（replication lag）

#### Symptoms（症状）

副本延迟告警（`replay_lag` >30s）；读副本数据陈旧；报表口径与主库不一致。

#### Troubleshooting commands（排查命令）

```bash
psql -h {db_replica_host} -U {db_user} -d {app_db} -c \
  "select now() - pg_last_xact_replay_timestamp as replay_lag"
psql -h {db_host} -U {db_user} -d {app_db} -c \
  "select client_addr, state, sync_state, replay_lag from pg_stat_replication"
```

#### Remediation（处置）

```bash
# 1) 找主库突发写入源（批量任务/大事务）并限流
psql -h {db_host} -U {db_user} -d {app_db} -c \
  "select pid, left(query,80) from pg_stat_activity where state='active' and query ~* 'insert|update|copy' order by query_start limit 10"
# 2) 网络带宽/磁盘 IO 排查；3) 持续追不上则评估重启副本流复制
```

#### Escalation criteria（升级标准）

延迟 >5 分钟或持续上升 15 分钟 → 升级 P2；副本断流且备份窗口临近 → 升级 P2 并通知 DBA 值班。

<a id="rb-redis-memory"></a>

### RB-4 Redis 内存满或出现驱逐（redis memory / eviction）

#### Symptoms（症状）

`used_memory` 达 `maxmemory`；`evicted_keys` 增长告警；缓存命中率骤降、后端 DB 压力上升。

#### Troubleshooting commands（排查命令）

```bash
redis-cli -h {redis_host} info memory | grep -E "used_memory_human|maxmemory_human|mem_fragmentation"
redis-cli -h {redis_host} --memkeys | head -20
redis-cli -h {redis_host} info stats | grep -E "evicted_keys|keyspace_hits|keyspace_misses"
```

#### Remediation（处置）

```bash
# 1) 定位大 key 与过期策略配置；2) 调大 maxmemory（须有内存余量）或清理非持久 key 前缀
redis-cli -h {redis_host} config set maxmemory 12gb   # 示例：按审批值设置
# 3) 驱逐策略确认 allkeys-lru / volatile-lru 与设计一致
redis-cli -h {redis_host} config get maxmemory-policy
```

#### Escalation criteria（升级标准）

调参后 30 分钟内再次打满，或出现 OOM restart → 升级 P2；主从同时打满 → P2 并评估扩容。

<a id="rb-queue-backlog"></a>

### RB-5 队列积压（queue backlog）

#### Symptoms（症状）

队列深度告警超阈值持续增长；任务处理延迟上升；下游消费方报错或空转。

#### Troubleshooting commands（排查命令）

```bash
curl -s "https://grafana.{env}.example.internal/api/dashboards/queue-depth" >/dev/null  # 人工查看队列深度面板
journalctl -u {app_name}-worker -n 100 --no-pager | tail -20
psql -h {db_host} -U {db_user} -d {app_db} -c \
  "select status, count(*) from task_queue group by status"   # 兄弟工单队列表的桩引用
```

#### Remediation（处置）

```bash
# 1) 定位慢消费（下游超时/毒消息）；2) 水平扩 worker
ssh ops@{bastion_host} "ssh ops@{node_ip} 'sudo /opt/ops/worker_scale.sh {app_name}-worker +2'"
# 3) 毒消息隔离到死信队列后重放
```

#### Escalation criteria（升级标准）

扩容后 30 分钟积压仍增长，或积压影响业务时效 SLA → 升级 P2；伴随 5xx 飙升 → 按 RB-6 合并处置并升 P1 评估。

<a id="rb-5xx-spike"></a>

### RB-6 5xx 飙升（5xx spike）

#### Symptoms（症状）

5xx 比例告警 >2%；用户端报错集中；负载均衡健康检查抖动。

#### Troubleshooting commands（排查命令）

```bash
ssh ops@{node_ip} "grep ' 5' /var/log/nginx/access.log | tail -20"
journalctl -u {app_name} --since "-30 min" --no-pager | grep -iE "error|exception" | tail -30
curl -s "https://api.{env}.example.com/healthz"; echo
```

#### Remediation（处置）

```bash
# 1) 按错误指纹定位（新版本发布？依赖故障？）；
# 2) 发布引发 → 立即回滚 §2.2；依赖故障 → 转对应 RB（RB-2/RB-4/RB-5）
# 3) 必要时从负载均衡摘除故障节点止血
curl -s -X DELETE "https://lb.{env}.example.internal/v1/pools/{app_name}/members/{node_ip}"
```

#### Escalation criteria（升级标准）

5xx >5% 或持续 10 分钟不收敛 → 升级 P1（P1 处置见 §6）；单节点故障且可摘除止血 → P2。

<a id="rb-cert-expiry"></a>

### RB-7 证书临期（certificate nearing expiry）

#### Symptoms（症状）

证书剩余有效期告警（<21 天）；浏览器链告警提前出现。

#### Troubleshooting commands（排查命令）

```bash
for h in {node_ip}; do openssl s_client -connect $h:443 -servername {domain} </dev/null 2>/dev/null | openssl x509 -noout -enddate; done
```

#### Remediation（处置）

按 §2.5 完成换证（续期或新证书）；验证全节点同步。

#### Escalation criteria（升级标准）

剩余 <7 天仍未完成换证 → 升级 P2；已过期 → 立即 P1（对外不可用风险）。

<a id="rb-backup-failure"></a>

### RB-8 备份失败（backup failure）

#### Symptoms（症状）

夜间备份任务告警失败；备份目录/对象存储无当日新对象；校验和任务失败。

#### Troubleshooting commands（排查命令）

```bash
journalctl -u backup-job --since "-12 h" --no-pager | tail -30
ls -lh /var/backups/{app_db}/ | tail -5
```

#### Remediation（处置）

```bash
# 1) 手动重跑一次全量备份
ssh ops@{bastion_host} "sudo /opt/ops/backup_run.sh {app_db} {bucket}"
# 2) 失败根因分类：空间（RB-1）/ 凭据（§2.4 轮换遗留）/ 网络到 {bucket}（对象存储端点）
# 3) 确认最近一个可用备份点仍满足 RPO（见 §4）
```

#### Escalation criteria（升级标准）

连续 2 晚失败，或最近可用备份点超出 RPO → 升级 P2 并同步 DBA；备份系统整体不可用 → P1 评估。

<a id="data-recovery"></a>

## 4. 数据恢复决策

- **时间点恢复（PITR，`/opt/ops/pitr_restore.sh`）**：适用于逻辑损坏（误删表/误更新）、需要恢复到损坏前一刻的场景。恢复到新实例，验证后再切流。基档：WAL 归档保留 ≥7 天，全量基础备份每日一次。
- **逻辑备份恢复（`/opt/ops/oss_restore.py`）**：适用于单表/单库粒度找回、跨环境抽样比对。从 `{bucket}` 拉取最近校验通过的全量 + 增量。
- **选择口诀**：要"回到某一刻"用 PITR；要"捞一张表"用逻辑恢复；两者都先在隔离实例演练再动生产。
- **RPO/RTO 口径**：RPO ≤15 分钟（PITR）、≤24 小时（仅逻辑备份）；恢复操作本身必须先读《恢复演练手册》（兄弟工单产物，节点路径 `/opt/ops/docs/recovery-drill-manual.md`，引用见 §1.3；本包内不含其正文）并在 staging 完成过同版本演练。
- 恢复完成后按 §6 上报并补演练记录。

<a id="go-live"></a>

## 5. 上线检查清单

见独立交付物 `docs/go-live-checklist.md`（30 项 `- [ ]`，每项回链本手册对应小节；由 `scripts/check_checklist.py` 断言数量与格式）。上线放行以该清单全部勾选为准。

<a id="oncall-escalation"></a>

## 6. On-Call 与升级

| 级别 | 定义 | 首响时限 | 处置时限 | 升级动作 |
|---|---|---|---|---|
| P1 | 生产不可用或数据安全风险（对外 5xx >5%、主库不可连、证书过期、大面积数据损坏） | 5 分钟 | 止血 1 小时 | 值班经理 + 核心团队会诊；每 15 分钟播报 |
| P2 | 部分功能受损或有明确资损风险（连接反复耗尽、积压超 SLA、备份连续失败） | 15 分钟 | 4 小时 | 值班经理知悉；必要时拉对应模块负责人 |
| P3 | 有告警但无业务影响（副本短延迟、单副本 Redis 抖动、阈值边缘波动） | 1 小时 | 当日 | 记录工单，次日复盘 |
| P4 | 优化与巡检发现（容量趋势、配置漂移） | 次日 | 排期 | 工单跟踪 |

- 升级链：值班 on-call → 值班经理 → 模块负责人 → 核心团队会诊。任何 P1 必须出具事后复盘（时间线/根因/改进项）。
- 每季度按 §4 演练手册做一次恢复演练 + 一次 P1 桌面推演。
