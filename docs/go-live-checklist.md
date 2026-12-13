# 上线检查清单（Go-Live Checklist）

> 勾选规则：每项验证通过才可勾选；全部勾选方可放行上线。每项回链《运维手册》对应小节。任何一项无法通过即阻塞上线，按手册 §6 升级。
> 本清单共 30 项，覆盖订单点名的：删除保护、内网访问、备份与演练、告警通知、日志脱敏抽查、密钥扫描、镜像漏洞扫描、最小权限，及环境特有项（WORM 锁、复制启用、保留期审批）。

## A. 数据保护

- [ ] 生产数据库已启用删除保护（防误删角色/扩展不可删除标识）——验证见[手册 §2.4](ops-handbook.md#daily-ops)
- [ ] 全量备份每日成功且校验和入库（最近 1 个备份点 <24h）——[手册 RB-8](ops-handbook.md#rb-backup-failure)
- [ ] WAL 归档连续，PITR 恢复窗口 ≥7 天——[手册 §4](ops-handbook.md#data-recovery)
- [ ] 备份桶已启用 WORM 锁（对象写入后保留期内不可删改）——[手册 §4](ops-handbook.md#data-recovery)
- [ ] 恢复演练已在本季度完成并留记录（staging 同版本演练）——[手册 §4](ops-handbook.md#data-recovery)
- [ ] 数据保留期策略已获审批并落实到归档任务——[手册 §4](ops-handbook.md#data-recovery)

## B. 网络与访问

- [ ] 数据库/Redis 无公网入口，仅内网安全组可达——[手册 §1.2](ops-handbook.md#env-overview)
- [ ] 所有运维访问经堡垒机两跳，直连 SSH 已禁用——[手册 §1.2](ops-handbook.md#env-overview)
- [ ] 生产节点与中间件启用最小权限访问（角色分离，无共享超级账号）——[手册 §2.4](ops-handbook.md#daily-ops)
- [ ] 堡垒机会话审计开启且日志保留 ≥90 天——[手册 §1.2](ops-handbook.md#env-overview)

## C. 发布与回滚能力

- [ ] 应用健康检查 `/healthz` 全节点通过——[手册 §2.1](ops-handbook.md#daily-ops)
- [ ] 回滚脚本在 staging 实测成功（含版本号回读）——[手册 §2.2](ops-handbook.md#daily-ops)
- [ ] 数据库迁移经不可逆变更评估（含回滚预案）——[手册 §2.2](ops-handbook.md#daily-ops)
- [ ] 负载均衡摘除/挂载节点流程实测可用——[手册 §2.3](ops-handbook.md#daily-ops)

## D. 密钥与配置

- [ ] 全部配置与密钥仅来自环境变量（仓库与镜像无明文）——[手册 §2.4](ops-handbook.md#daily-ops)
- [ ] 密钥扫描通过（CI 正则扫描零命中）——[手册 §2.6](ops-handbook.md#daily-ops)
- [ ] DB 密码与 JWT 签名密钥轮换流程已演练（双凭据并存窗口 ≥24h）——[手册 §2.4](ops-handbook.md#daily-ops)

## E. 可观测与告警

- [ ] 告警通知通道打通（staging 测试告警实收）——[手册 §2.6](ops-handbook.md#daily-ops)
- [ ] 8 类故障告警规则全部配置且 runbook_url 与手册锚点互检通过——[手册 §3](ops-handbook.md#incident-runbooks)
- [ ] P1–P4 值班表与升级链已发布并知会全员——[手册 §6](ops-handbook.md#oncall-escalation)
- [ ] Grafana 三环境仪表盘可访问且数据新鲜——[手册 §1.2](ops-handbook.md#env-overview)

## F. 日志与隐私

- [ ] 日志脱敏抽查通过（抽样 100 行，无明文手机号/密码/令牌）——[手册 §2.1](ops-handbook.md#daily-ops)
- [ ] 日志轮转与磁盘水位告警配置完成——[手册 RB-1](ops-handbook.md#rb-disk-full)

## G. 镜像与证书

- [ ] 应用镜像漏洞扫描通过（高危项清零或有豁免审批）——[手册 §2.1](ops-handbook.md#daily-ops)
- [ ] HTTPS 证书剩余有效期 >21 天且续期流程实测——[手册 §2.5](ops-handbook.md#daily-ops)、[RB-7](ops-handbook.md#rb-cert-expiry)

## H. 容量与容灾

- [ ] 数据库流复制已启用且副本延迟 <30s——[手册 RB-3](ops-handbook.md#rb-replication-lag)
- [ ] Redis maxmemory 与驱逐策略按设计配置——[手册 RB-4](ops-handbook.md#rb-redis-memory)
- [ ] 队列消费能力压测通过（积压可在 SLA 内消化）——[手册 RB-5](ops-handbook.md#rb-queue-backlog)
- [ ] 磁盘水位 <60% 且清理流程演练过——[手册 RB-1](ops-handbook.md#rb-disk-full)
- [ ] 5xx 止血路径演练过（摘节点/回滚二选一实测）——[手册 RB-6](ops-handbook.md#rb-5xx-spike)
