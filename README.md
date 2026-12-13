# 运维手册交付包（部署、回滚、故障处置与上线检查清单）

面向运维团队与核心团队 on-call 的一体化运维文档包：手册 + 独立上线清单 + runbook↔告警规则互检 + 四道机器验证闸。**全部资源名为占位符，全部内容为虚构示意**——不含真实 IP、密码、人名、电话；示例域名统一用 `*.example.internal` / `*.example.com`。

## 交付物

| 文件 | 内容 |
|---|---|
| `docs/ops-handbook.md` | 运维手册（6 节）：环境概览 / 日常运维（6 项 × 前置检查-步骤-验证-回滚）/ 故障 Runbook（8 类 × 症状-排查-处置-升级）/ 数据恢复决策 / 上线清单入口 / On-Call 与升级（P1–P4） |
| `docs/ops-handbook.pdf` | 手册 PDF 导出（与 MD 同源渲染；sha256 见 `evidence/pdf_checksum.json`） |
| `docs/go-live-checklist.md` | 独立上线检查清单：30 项 `- [ ]`，每项回链手册小节 |
| `docs/runbook-cross-reference.md` | Runbook↔告警规则对照表（脚本自动生成） |
| `alerts/alert-rules.example.yml` | 告警规则桩样例（`runbook_url` 字段来源；正式版本由兄弟工单维护） |
| `scripts/` | `check_structure.py` / `check_crossref.py` / `check_checklist.py` / `check_text_scan.py` / `build_pdf.py` / `run_all.py` |
| `evidence/verify_output.txt` | run_all 全程逐闸原始输出 + pass/fail 汇总（含两个演示：坏锚点夹具必红、违例夹具必被抓） |

## 验证（verification）

```bash
python scripts/run_all.py        # 全部闸 + 演示，任一失败 exit 1
python scripts/build_pdf.py      # 重建 PDF 并输出 sha256（离线渲染）
```

| 闸 | 断言 |
|---|---|
| G1 结构 | 8 类故障 runbook 各含 Symptoms / Troubleshooting commands / Remediation / Escalation criteria 四段且各带 ≥1 命令块；日常运维 6 项 × 四段；命令块仅占位符（无 IP 字面量、无白名单外域名、无明文密码赋值） |
| G2 锚点互检 | `alerts/*.yml` 每个 `runbook_url` 在手册中有对应 `<a id>` 锚点（8/8），并自动生成对照表；坏锚点夹具演示必须变红 |
| G3 清单 | `- [ ]` ≥25（实交 30），每项回链手册 |
| G4 脱敏 | 手册+清单+对照表+README+告警桩+PDF 提取文本全扫：IP/电话/明文密码/密钥形态/工单号/本机路径零命中；违例夹具演示必须被抓 |

环境：Python 3.13（Windows）、python-markdown、pypdf（页数/文本提取）、本机 Edge/Chrome headless（离线渲染 PDF，无第三方 SDK、无网络调用）。

## 兄弟工单产物接口桩（integration points）

手册命令引用兄弟工单产物：`/opt/ops/rollback.sh`、`/opt/ops/oss_restore.py`、`/opt/ops/pitr_restore.sh`、告警管线 alert-relay——本包内仅作接口桩引用（含 `alerts/alert-rules.example.yml`），以其正式版本为准。

## 虚构数据声明

所有资源名、域名、数值均为占位符或虚构示意；不含客户名称。扫描器对交付全文（含 PDF 提取文本）做真实 IP/电话/明文密码/密钥形态正则扫描，零命中为放行条件之一。
