# @lisp CAD应用云管理系统 - 自动化维护指南

## 概述

本项目提供了一套完整的自动化维护系统，用于管理包含多个git子模块的CAD应用云管理系统。

## 快速开始

### 1. 查看可用命令
```bash
make help
```

### 2. 安装开发环境
```bash
make dev-setup
```

### 3. 同步所有项目
```bash
make sync           # 同步子模块
make sync-projects  # 同步独立项目
make all            # 同步所有（子模块+独立项目）
```

## 主要功能

### 代码质量检查
```bash
# 运行代码检查（子模块）
make lint

# 运行代码检查（独立项目）
make lint-projects

# 运行代码检查并自动修复
make lint-fix

# 检查git暂存区的文件
make lint-staged

# 安装git pre-commit钩子
make lint-install

# 清除lint缓存
make lint-cache
```

### 包管理
```bash
# 列出所有包
make packages-list

# 检查包规范
make packages-check

# 推送包（示例）
./push-pkg.sh <包名> "提交信息" --lint
```

### 文档和构建
```bash
# 生成文档
make docs

# 构建VSCode扩展
make build-vscode

# 测试VSCode扩展
make test-vscode
```

### 定时任务（Fcron）
```bash
# 安装定时任务（每天凌晨2点同步）
make cron-install

# 移除定时任务
make cron-remove

# 查看定时任务状态
make cron-status
```

**Fcron优势**：
- 系统关机错过的任务会在开机后自动补执行
- 支持任务频率控制
- 支持依赖等待

### 项目状态
```bash
# 显示项目状态
make status            # 子模块状态
make status-projects   # 独立项目状态

# 运行所有检查
make all
```

## Git钩子

项目包含以下Git钩子：

### pre-commit钩子
- 在提交前自动运行代码检查
- 确保代码质量

### post-checkout钩子
- 在切换分支后提示是否同步子模块
- 保持子模块同步

## 定时任务

### 自动化员工（atlisp-worker，推荐）

生产环境由 systemd 常驻服务 `atlisp-worker` 驱动（`automation/work-service.sh`），
不再依赖 cron/fcron：

- 服务单元：`automation/atlisp-worker.service`（安装：`sudo automation/install-service.sh`）
- 任务编排完全由数据驱动：`automation/schedule.json`（默认基线）→ `logs/schedule.json`（生效配置）
- 支持按天去重、宽限期补跑（`grace_seconds`）、按优先级并发（双通道：本地模型 AI 通道
  串行 1 路、云端模型 AI 通道独立自适应最多 3 路，二者可同时运行；普通任务 2 路）
- 每天 06:00 的自我迭代任务会分析运行指标并**自动改写自身调度**（候选配置经
  `validate-schedule.py` 校验通过才生效，历史备份在 `logs/schedule-history/`；
  校验器强制保留 `self-review`、`introspection`、`ai-forum` 三个任务，防止常态能力被优化掉）
- AI 报告有效性按「非空 + mtime ≥ 本次任务开始」判定；未写出报告时回退只写
  `*.attempt-fallback.bak`，不覆盖正式报告路径（防止残留转储被误判为成功）
- AI 任务超时按即败型处理（同 prompt 重试大概率再超时，直接归档失败 + 邮件告警）
- opencode 集成（v2.0.29）：每次 `opencode run` 预分配会话 ID（`--session ses_worker_<task>_<ns>`）
  并带 `--title worker-<task>-<ts>`；超时/停服时 kill 进程组后按 ID 删除服务端会话，避免
  「客户端已杀、服务端继续生成」的孤儿会话与孤儿产物。异常退出（SIGKILL/断电）遗留的
  `logs/oc-*.sid` 会在下次启动时按 ID 清理
- `--format json` 解析事件流：只把 `text` 事件写入 `logs/opencode-<task>.log`（无 ANSI/TUI 噪声，
  ai-plan 直接拿到干净内容）；`tool_use` 汇总工具调用；`step_finish` 统计 token/费用并追加到
  `logs/opencode-usage.jsonl`；`error` 给出结构化错误类型，便于区分模型不可用/鉴权/网络故障
- 超长提示词（>100KB）改用 `--file` 附件传入，省掉模型先 read 文件的往返
- CLI 能力自动降级：启动预检 `--format` / `--session` / `--file`，老版本缺参数时退回纯文本
  解析、标题查找清理与「先读文件」提示，不会因升级直接失效
- 可选 `OPENCODE_MODEL` / `OPENCODE_AGENT`（写进 `/etc/atlisp/atlisp-worker.env`）固定自动化
  使用的模型/agent；不设则用 `~/.config/opencode/opencode.json` 的默认值
- 本地模型窗口：`LOCAL_WINDOWS`（默认 `09:00-12:00,14:00-18:00`，逗号分隔 HH:MM-HH:MM，
  支持跨零点）内启动的 AI 任务改用 `LOCAL_MODEL`（默认本地 `vllm/atlisp`），并把
  ai-improve 执行间隔缩短到 `IMPROVE_LOCAL_INTERVAL`（默认 300s；自适应范围
  `IMPROVE_LOCAL_MIN`~`IMPROVE_LOCAL_MAX`，默认 120~900s）。置空 `LOCAL_MODEL` 可关闭
- 本地模型慢速宽容：本地模型任务使用独立的 `LOCAL_AI_TASK_TIMEOUT`（默认 5400s=90 分钟，
  取不低于调用方要求）、`LOCAL_AI_STALL_TIMEOUT`（默认 1800s）与 `LOCAL_AI_STALL_GRACE`
  （默认 600s），避免本地 `vllm/atlisp` 较慢时被 1800s/900s 超时或 600s 看门狗判卡死；
  `ai-improve` 本地模型普通任务使用 `IMPROVE_LOCAL_TIMEOUT`（默认 5400s），提示词时间预算
  随超时动态放宽（可从容分步执行，不因赶时间跳过验证）。云端/远端任务与重型任务仍沿用原
  超时与闲时窗口策略。均可经 `/etc/atlisp/atlisp-worker.env` 覆盖。
- 双通道模型并发：按任务最终模型分流到独立通道——本地模型（`vllm/*`、`local/*`、
  `ollama/*` 等，或空模型沿用 opencode 默认本地模型）进入本地通道，**不并行**，上限
  `LOCAL_MAX_CONCURRENT`（默认 1）；云端模型（如 `deepseek/*`）进入云端通道，上限
  `CLOUD_MAX_CONCURRENT`（默认等于 `MAX_CONCURRENT`=3）并按负载/可用内存自适应。
  因此允许「1 个本地任务 + N 个云端任务」同时运行；同一通道内仍受各自上限约束。
- 任务级模型策略：任务 JSON 的 `model` 字段（`auto`/`local`/`cloud`，默认 `auto`；
  `schedule.json` 任务项也可选 `model`，由 `schedule.sh` 传给 `create_task` 并经
  `validate-schedule.py` 校验）：
  - `local`：强制本地通道与本地模型（任何时段均可显式指定，仍受本地 1 路约束）；
  - `cloud`：强制云端通道与云端模型（任何时段均可显式指定，本地窗口内也可与本地任务并行）；
  - `auto`：`CLOUD_AI_TASK_TYPES`（默认 `ai-plan,ai-execute-plan,ai-forum,ai-article,
    ai-suggest,ai-self-review,ai-introspect,ai-agent-optimize`）走云端；其余任务与
    `ai-improve` 跟随当前时间窗口模型（本地窗口→本地通道，其余→云端通道）。
  `ai-improve` 仍为单实例（`improve.lock`），但调度门控只检查目标通道是否已满，
  不再因另一通道有任务而阻塞；其任务记录会写入 `model_used`/`lane`。
  `status.json` 增加 `active_local`/`active_cloud` 与 `concurrency.local_limit`/
  `local_max`/`cloud_limit`/`cloud_max`，同时保留 `ai_limit`/`ai_max`（两通道合计）、
  `model`/`model_is_local` 记录当前时间窗口默认模型
- 夜间廉价模型：窗口（默认 18:05 → 次日 08:30，`NIGHT_START`/`NIGHT_END` 可调，HH:MM
  支持跨零点，start 含 end 不含）内启动的 AI 任务自动改用 `NIGHT_MODEL`（默认
  `deepseek/deepseek-flash`）降成本；self-review（06:00）也在窗口内，introspection（09:00）
  与 08:30-18:05 白天时段的临时任务用默认模型。置空 `NIGHT_MODEL` 即关闭；
  实际使用的模型会记录在 `logs/worker.log` 的 `Calling opencode (model=…)` 与
  `logs/opencode-usage.jsonl` 的 `model` 字段
- 重型 CAD/项目数据 PLAN 项不再被 analyzer 过滤：归类为独立 kind `plan-heavy-cad`
  （兼容保留 `evidence.heavy_cad` 标记）并保留在任务队列，不占普通生成配额；
  worker 为其分配延长超时 `IMPROVE_HEAVY_TIMEOUT`（默认 3600s，且不低于普通超时）、
  更长提示词时间预算与更多尝试次数 `IMPROVE_HEAVY_MAX_ATTEMPTS`（默认 3），
  维护重试与保留期也延长（`IMPROVE_HEAVY_BLOCKED_RETRY_AFTER` 默认 7200s、
  `IMPROVE_HEAVY_BLOCKED_MAX_RETRIES` 默认 3、`IMPROVE_HEAVY_ARCHIVE_AFTER` 默认 30 天）
- 重型任务只在**闲时**执行并强制使用**云端模型**，绝不使用本地模型：
  闲时窗口由 `IMPROVE_HEAVY_IDLE_WINDOWS` 定义，默认
  `00:00-08:30,12:00-14:00,18:00-24:00`；窗口外自动延后重型任务，先执行普通任务。
  若当前闲时窗口剩余时间不足该任务超时预算（`IMPROVE_HEAVY_TIMEOUT`），也会延后到下一个
  足够长的闲时窗口，避免启动后跨入本地模型/忙时窗口。
  云端模型选择顺序：`IMPROVE_MODEL`（仅当其非本地）→ `HEAVY_MODEL` → `NIGHT_MODEL`
  → `OPENCODE_MODEL`（均跳过本地模型）。`IMPROVE_HEAVY_IDLE_ONLY=0` 可关闭闲时门控
  （仍强制云端模型）
- **双机联合工作（ai02 远端执行器）**：本机 `ai` 保留调度/本地模型/重型任务窗口约束，
  云端模型任务可卸载到 `ai02` 执行，利用其 28 核 / 32GB 可用内存并行跑 AI 分析与持续改进；
  远端只做 CPU/云端模型任务，不占用本机 GPU，不运行 CAD GUI 或本地 LLM 推理：
  - 开关与容量（`/etc/atlisp/atlisp-worker.env` 可覆盖）：`REMOTE_ENABLED=1`、
    `REMOTE_HOST=ai02`、`REMOTE_WORK_DIR=/home/vitalgg/atlisp`、
    `REMOTE_MAX_CONCURRENT=1`（强制限制 1–2）、`REMOTE_MIN_MEM_AVAILABLE_MB=4096`。
    远端任务仍计入云端通道，受 `CLOUD_MAX_CONCURRENT` 与 `REMOTE_MAX_CONCURRENT` 双重上限约束；
    本地模型任务绝不进入远端通道（本地模型仍在本机 GPU 串行执行）。
  - 安全任务白名单 `REMOTE_SAFE_TASK_TYPES`（默认 `ai-review,ai-plan,ai-daily,ai-weekly,
    ai-learn,ai-suggest,ai-article,ai-self-review,ai-introspect,ai-improve`）：
    纯分析/报告类任务通过 `automation/remote-opencode-run.py` 在远端仓库执行 `opencode run`，
    沿用本机的 `--format json` 解析、stall 看门狗、会话清理、用量台账（`host` 字段）与日志契约；
    任务新产生的 `reports/`、`docs/`、`logs/schedule.proposed.json` 会回传本机并刷新 mtime。
  - 需修改本机工作区/需要本机 CAD/微信公众号/论坛抓取的任务仍在本机执行；
    `ai-execute-plan`、`autopost-content`、`ai-agent-optimize` 等不进入远端白名单。
  - `ai-improve` 在云端窗口/重型任务（强制云端）时由远端执行：同步本机
    `~/.atlisp/improve/{state,generated-tasks,self-review}.json` 与集成分支 →
    ai02 独立 worktree 执行/验证/提交 → 回传 state、报告、日志并 fetch 回
    `auto/improve-*` 分支；远端失败/预检不通过时自动回退本机执行，不丢弃任务。
    重型任务仍受 `IMPROVE_HEAVY_IDLE_WINDOWS` 与窗口剩余时间门控，即使由远端执行也只在
    闲时使用云端模型。
  - 每次远端任务启动前实时预检 ssh 可达、`MemAvailable` ≥ 阈值、opencode `--format json`
    与 helper 是否存在；预检失败或内存不足时自动回退本机云通道（不会把重型任务过滤/归档）。
  - **双机并行 improve lane**：当 `ai02` 上有远端 AI 任务运行时，worker 自动通过
    `automation/improve-lane.py pick` 选择下一个可执行队列任务并创建 `ai-improve-local`，
    在本机用独立 state 目录（`~/.atlisp/improve/lane-local`）、独立 worktree
    （`/tmp/atlisp-improve-local`）和云端模型运行（不使用本地 GPU），与 `ai02` 主 lane
    形成“ai 主机一个 + ai02 主机一个”并行。`parallel-claims.json` 将领取任务标记为
    running 并阻止远端主 lane 重复领取；远端 state 周期回传时通过 `materialize` 保留
    claim 与本地结果；完成后 `merge-result` 合并结果到主 state，本地 lane 提交停在独立
    `auto/improve-*` 分支等待 review/合并（不并发更新集成分支）。
  - **可断线重连远端作业**：远端 opencode/improve 任务由 `automation/remote-job-runner.py`
    以 `nohup setsid` 独立会话在 `ai02` 运行，本机仅每 5 秒轮询
    `~/.atlisp/remote-jobs/<job-id>/{request.json,status.json,stdout,stderr,output.log,cancel}`；
    本机 `worker` 重启、SSH 断开或本机重启不会杀掉远端作业。任务恢复为 pending 时
    按 `job-id = <task_id>-r<retry_count>` 重新连接已有作业：运行中继续等待、已完成直接
    拉取结果/state/报告/分支，不重复启动；卡死看门狗通过远端 `cancel` 文件取消（rc=125），
    远端超时由 runner 自行终止（rc=124）。远端 improve 运行期间每 5 秒回传 state，
    看板实时显示远端正在执行的改进任务；远端作业目录保留以便审计/重连。
  - **决策摘要自动分析与处理**：worker 每 `DECISION_AUTO_INTERVAL`（默认 300s）运行
    `automation/decision-auto.py --apply --quiet`，对看板决策摘要告警做保守自愈：
    - `ai-eval` 失败（能力注册表/工作队列等生成物过期）→ 自动重生成并复跑 ai-eval，
      仅生成物变化时自动提交；
    - 重型分类被误隔离 → 重跑 self-review 清理；
    - 可执行队列偏低 / 无动态任务 → 运行 improve-analyzer 刷新 overlay；
    - `auto/improve-integration` 有提交待合并 → 仅当无运行中任务且 packages 工作树干净时
      自动 merge（生成物冲突自动重生成，ai-eval 通过后提交并 push；受保护分支会建 PR），
      否则延后；
    - 已终结任务的旧 `auto/improve-*` 分支自动归档到 `refs/archive/improve/<sid>`
      （保留提交），不归档集成分支、运行中任务/active worktree 分支；看板统计也排除
      活跃 worktree 分支。
  - **真机 CAD 测试分配**：worker/improve 任务环境注入 `MCP_CAD_URL`（默认
    `http://192.168.1.53:8110`，当前为局域网 Windows AutoCAD 24.1s 真机，`ai` 与 `ai02`
    均可访问）；plan/feature/benchmark/eval 类 improve 任务提示词自动附加真机 MCP 使用说明，
    要求写测试先 `new_document` 新建临时文档、禁止修改用户当前图纸、测完关闭不保存；CAD
    主机可通过 `w:/atlisp/packages/` 访问本机 packages 源码。
  - `status.json` 增加 `active_remote` 与 `concurrency.remote_enabled/remote_host/
    remote_limit/remote_max/remote_healthy/remote_mem_mb`；dashboard 显示远端槽位。
  - 部署/更新远端代码：`systemd` 定时器 `atlisp-remote-sync.timer` 每 60 秒自动执行
    `automation/sync-remote.sh`（按 git HEAD 推送对象并 reset 远端各仓库，保留 ignored/
    untracked 运行数据；远端有 AI/改进任务运行时自动跳过；检查远端未提交 tracked 改动并
    拒绝覆盖；systemd 单元见 `automation/systemd/`）。也可手工运行
    `bash automation/sync-remote.sh` 立即同步（`SYNC_ALLOW_BUSY=1` 可强制在远端任务运行时同步）。
    同步日志：`logs/remote-sync.log`。
    `ai02` 上各仓库的 `origin` 已直接指向 `ssh://ai/home/vitalgg/atlisp/...`，且移除了 `gitee`
    remote 与 `refs/remotes/gitee/*`；`ai02` 的 pull/push 只走局域网 `ai` 主机，不再访问 Gitee。
    常用检查：`ssh ai02 'free -g; systemctl status semantic-kb ocr-app --no-pager'`。

#### ai-improve 任务分类

任务分类的单一事实源是 `automation/improve_taxonomy.py`，worker、analyzer、dashboard
共用同一份分类/中文标签/顺序/默认启用策略（看板 `/api/status` 也返回 taxonomy）：

| 分类 | kind | 默认自动 | 说明 |
|---|---|---:|---|
| 质量回归 `quality` | `eval-regression`、`drawing-metric-gap`、`kb-eval-gap` | ✅ | 评测/指标/检索失败项，优先修复 |
| 能力基准与契约 `capability` | `tool-contract-gap`、`drawing-benchmark-gap` | ✅ | 工具契约与识图绘图基准缺口 |
| 重型 CAD 专项 `heavy-cad` | `plan-heavy-cad` | ✅ | 依赖 CAD/真实项目数据的 PLAN 项，延长超时/重试/保留期，不占普通配额 |
| 功能演进 `feature` | `plan-high-value`、`plan-backlog`、`agent-feature`、`feature-plan` | ✅ | packages PLAN、agent 与 lib/kernel/server/atlispcc/vscode 功能计划 |
| 文档与元数据 `docs` | `docstring-missing`、`returns-missing`、`example-missing` | ❌ | 仅显式 `--kinds`/`IMPROVE_ALLOWED_KINDS` 启用 |
| 合规与治理 `governance` | `compliance-mapping` | ❌ | 需专业/人工校核，默认不自动执行 |
| 能力基准与契约（遗留） | `benchmark-coverage` | ❌ | 静态旧队列遗留项，默认不自动执行 |

analyzer 的新任务配额按分类分配：`quality` 30%（失败项优先）、`capability` 20%、
`feature` 50%（内部 plan 50% / agent 25% / extra 25%，未用配额按价值分回填）；
`plan-heavy-cad` 始终额外保留，不受 `max_new` 配额截断。查看任务与队列时，
看板会按上述分类分组展示，并标注哪些类型默认启用。

work-service.sh 使用的任务类型（schedule.json 的 `type` 字段）：
`sync`、`lint`、`optimize`、`generate`、`docs`、`clean`、`full-check`
以及 `ai-*` 系列（`ai-review`、`ai-suggest`、`ai-plan`、`ai-article`、`ai-self-review`、
`ai-introspect`、`ai-fix-all`、`ai-execute-plan`、`ai-forum` 等）。

### 社区需求扫描（ai-forum / ai-forum-3）

从明经论坛（`bbs.mjtd.com`）定期提取真实需求，转成可审批的开发计划：

- `ai-forum`：首页，每周一/四 07:30
- `ai-forum-3`：AutoLISP/Visual LISP 编程技术版（`forum-3`），每周二/五 07:45，
  `data` 为 `board:3`（同一处理器按 `board:N` 切换版块）

1. `automation/forum-scan.py` 抓首页热帖（标题/浏览/回复/新帖标记）+ 热帖首楼正文，
   输出 `reports/forum-digest-<date>.md`；GBK 自动转 UTF-8，已见帖 ID 记在
   `logs/forum/seen.json`（只增不重分析）。加 `--board 3` 可扫指定版块
   （如 `forum-3` AutoLISP/Visual LISP 编程技术），`make forum-scan BOARD=3`。

   **反爬处理**（`automation/forum_http.py`，不尝试绕过）：
   - 识别 JS 跳转/验证码、403/429/503、以及「版块/帖子正文标记缺失」的挑战页；
   - 基础延迟 2s，遇挑战指数退避（上限 30s），有 `Retry-After` 时按它等待；
   - 连续 `--max-challenges`（默认 3；`forum-scan` 默认 2）次挑战即熔断，
     保存已抓内容并停止，不继续压站；
   - 被拦截的详情标记为「反爬拦截」，不写入正文缓存；
   - 可用 `--delay/--max-delay/--cooldown/--max-challenges` 调整。
2. `ai-forum` 任务把摘要交给 AI，对照 `packages/`、`lib/src/`、`atlispcc/` 判断
   已覆盖/部分覆盖/未覆盖，写 `reports/forum[-N]-insights-<date>.md`。
3. 报告中的 Top 候选（最多 3 条、工作量 S/M）写入 `reports/forum-candidates-<date>.json`，
   由 worker 自动转成计划（`plans/pending/`，不会直接改代码）。
4. **论坛需求自动评估并执行**：worker 每 5 分钟（以及批准检查时）对 `plans/pending/`
   中的“论坛需求: ...”计划运行 `automation/forum-plan-eval.py --apply`：
   - 校验结构完整性、目标路径/包是否存在（允许现有包内新增文件）、工作量 S/M；
   - 拦截高危内容（`rm -rf`、强制推送、生产数据库操作、盗版/软件下载等）；
   - 工作量 L / 目标不存在 / 高危项自动拒绝到 `plans/rejected/`（原因写入
     `rejection_reason` 与 `auto_eval`），通过项自动批准到 `plans/approved/`；
   - 评估报告写 `reports/forum-plan-eval-<timestamp>.json`；
   - 简繁类计划若检测到本地离线字典（`vscode/node_modules/pinyin4js/lib/dict/chinese.dict.js`）
     会附带数据源提示，避免执行时联网。
   通过项由 `process_approved_plans` 生成 `ai-execute-plan` 任务，worker 对
   `ai-execute-plan` 全局串行（一次只跑 1 个），避免多个计划并发修改同一工作树；
   同一包内的多个计划按 priority 依次执行。AI 计划仍保留人工审批，不受论坛自动评估影响。

人工审阅与执行：

```bash
bash automation/plan-manager.sh list          # 看待审批计划
bash automation/plan-manager.sh show <id>     # 看内容
bash automation/plan-manager.sh approve <id>  # 批准 → worker 生成 ai-execute-plan 任务
python3 automation/forum-scan.py --out /tmp/digest.md --top 5   # 手工试抓（首页）
python3 automation/forum-scan.py --board 3 --out /tmp/f3.md     # 手工试抓（forum-3）
make forum-crawl                                                # 全站限速扫描（约 4 分钟）
```

### 传统 cron/fcron（备选）

如需独立于 worker 的兜底定时，仍可用上面的 `make cron-install/cron-remove/cron-status`；
worker 的 `grace_seconds` 补跑机制与 fcron 的"错过后开机补执行"等价。

## CI/CD

项目包含Gitee CI配置（`.gitee/ci.yml`），提供：

- 代码质量检查
- 包规范检查
- 编码检查（UTF-8）
- VSCode扩展构建
- 文档生成
- 扩展部署（仅标签触发）

## 脚本说明

### sync-all.sh
增强版子模块同步脚本，支持：
- `--force` 强制同步
- `--check` 仅检查状态
- `--quiet` 静默模式
- 详细日志记录

### push-pkg.sh
增强版包推送脚本，支持：
- `--check` 仅检查不推送
- `--lint` 推送前运行lint检查
- `--force` 强制推送

### setup-cron.sh
定时任务配置脚本，支持：
- `--install` 安装定时任务
- `--remove` 移除定时任务
- `--list` 列出当前任务
- `--status` 显示状态

### automation/ 目录（自动化员工）

| 脚本 | 职责 |
|---|---|
| `work-service.sh` | worker 主服务：监听任务队列、按调度建任务、并发执行、重试、状态上报（含 ai02 远端执行通道） |
| `remote-job-runner.py` | ai02 可断线重连远端作业运行器（`run/status/cancel`；独立会话、状态/输出/取消文件） |
| `decision-auto.py` | 决策摘要自动分析/自愈（ai-eval 修复、误隔离清理、空闲自动合并、历史分支归档） |
| `test_decision_auto.py` | 决策摘要自动处理单元测试 |
| `improve-lane.py` | 双机并行 improve 本地 lane 辅助（pick/claim/materialize/prepare/merge-result） |
| `test_improve_lane.py` | 本地并行 lane claim/materialize/merge 单元测试 |
| `remote-opencode-run.py` | ai02 远端 opencode 包装器（兼容旧流式模式；新任务走 remote-job-runner） |
| `test_remote_job_runner.py` | 远端作业运行器单元测试（opencode/improve/cancel） |
| `sync-remote.sh` | 把本机各 git 仓库 HEAD 同步到 ai02 远端执行器（保留远端运行数据；定时器每 60s 自动执行） |
| `systemd/atlisp-remote-sync.{service,timer}` | ai → ai02 局域网仓库自动同步定时器（systemd 安装单元） |
| `schedule.sh` | 数据驱动调度（`source` 进 worker）：按天去重、宽限补跑、校验后应用自迭代调度 |
| `schedule.json` | 调度默认基线（生效配置在 `logs/schedule.json`） |
| `validate-schedule.py` | 校验 AI 生成的候选调度（类型/时间/优先级/days/schema + 关键任务保护） |
| `self-review.sh` | 汇总运行指标，生成 06:00 自我迭代任务的输入 |
| `introspect.sh` | 汇总决策与教训，生成 06:30 自省任务的输入 |
| `project-analyzer.py` | 扫描 git/lint/测试/文档/技术债，生成《开发建议报告》 |
| `forum-scan.py` | 抓取 bbs.mjtd.com 首页或指定版块（`--board N`）热帖 + 首楼正文，生成 Markdown 摘要（GBK→UTF-8、新帖标记、状态去重） |
| `forum-crawl.py` | 全站限速扫描：发现全部版块 → 列表页 → 高价值帖首楼；默认 2–3s/请求，自适应退避 + 反爬熔断，增量状态可续跑；输出 JSON + Markdown |
| `forum_http.py` | 论坛 HTTP 公共层：反爬检测、指数退避、`Retry-After`、连续挑战熔断（不绕过验证） |
| `test_forum_http.py` | 反爬检测与限速器单元测试（`python3 -m unittest`） |
| `log-manager.sh` | 日志轮转/清理（保留策略见文件头配置）；由 `clean` 任务自动调用 |
| `plan-manager.sh` | 计划审批（list/approve/reject/expire/status） |
| `forum-plan-eval.py` | 论坛需求计划自动评估/批准/拒绝（`--apply` 后由 worker 转 `ai-execute-plan`；`ai-execute-plan` 串行执行） |
| `test_forum_plan_eval.py` | 论坛计划自动评估器单元测试 |
| `check-vllm.sh` | 本地 vllm 服务就绪检查（`check` / `wait`） |
| `smart-scheduler.sh` | 独立任务队列调度器（备选，生产用 worker） |
| `install-service.sh` | 安装 systemd 服务与 `/etc/atlisp/atlisp-worker.env`（0600，存 VLLM_API_KEY） |
| `wechat/publish.sh` | 文章 Markdown → 网页版 + 公众号正文 + 封面，并上传公众号草稿（`--publish` 才直接发布） |

文章发布到公众号（每日 05:00 `ai-article` 之后自动执行）：

- 模式由 `WECHAT_ARTICLE_MODE` 控制：`draft`（默认，只建草稿，人工在后台发表）/ `publish` / `dry-run` / `off`
- **`publish` 用的是 `freepublish/submit`（发布），不是群发**：文章进「发表记录」、有链接，
  但不会推到粉丝会话、也不出现在公众号主页「全部消息/文章列表」里 —— 2026-10-30 起改为
  `draft`，由人工在后台点「群发/发表」，避免出现「发了但列表里看不到」
- 发布动作经 `WECHAT_RELAY_HOST`（默认 `atlisp.cn`）跳板执行：构建在本机，只有跳板机出口 IP 在公众号白名单内；凭据取跳板机 `~/www/@lisp/server/.env` 的 `WX_MP_APPID`/`WX_MP_SECRET`，不经网络传输
- 构建产物在 `logs/wechat/<日期>-<包名>/`，结果记录在 `logs/wechat-publish.log`；失败不影响文章任务

常用维护命令：
```bash
systemctl status atlisp-worker           # 服务状态
journalctl -u atlisp-worker -f           # 实时日志
bash automation/log-manager.sh status    # 日志/任务占用
bash automation/plan-manager.sh list     # 待审批计划
python3 automation/validate-schedule.py logs/schedule.json   # 校验生效调度
```

## 日志

所有操作日志保存在 `logs/` 目录：
- `sync.log` - 同步日志
- `lint.log` - 代码检查日志
- `docs.log` - 文档生成日志
- `worker.log` - worker 运行日志（含 AI 任务耗时/重试/失败）
- `opencode-<task>.log` - 单次 AI 会话输出

体积控制：worker 主循环对超过 `LOG_ROTATE_SIZE`（默认 10MB）的日志做一次轮转备份；
每天的 `clean` 任务调用 `automation/log-manager.sh cleanup`，保留最新
10 个 `opencode-*.log`、100 个已完成任务文件，并清理遗留的
`prompt-*`/`opencode-out-*` 临时文件。`logs/`、`tasks/`、`plans/`、`reports/` 均已 gitignore。

## 故障排除

### 权限问题
```bash
chmod +x sync-all.sh push-pkg.sh automation/*.sh
```

### Git钩子不工作
```bash
make lint-install
```

### 定时任务不执行
```bash
# 自动化员工（worker）
systemctl status atlisp-worker
journalctl -u atlisp-worker -n 100

# 传统 cron
systemctl status cron
tail -f /var/log/syslog | grep CRON
```

### AI 任务全部快速失败（约 10 秒）
多为 opencode CLI 升级后参数不再兼容（例如 v2.0 移除了 `--pure`）。
worker 启动时会预检 `OPENCODE_FLAGS`，失败时写 `[ERROR] opencode run 不支持参数 ...`；
按提示修正 `automation/work-service.sh` 的 `OPENCODE_FLAGS` 后重启服务。
```bash
grep -a '\[ERROR\]' logs/worker.log | tail -5
```

### Lint工具不存在
```bash
cd atlisp-lint && npm install
```

### CAD 池与双 CAD 运维要点（2026-12-26）

- **找真实 PID 用 `cad_pool_discover`**：池条目 key 可能陈旧（如 `autocad-20404` 而真实 PID 31892），恢复/清理以 discover 返回的真实 PID 为准；mcp-server 的 discover 会对 PID 后缀不一致告警并刷新条目。
- **只按 PID kill**：同机可能同时运行 T20 天正建筑（AutoCAD 2022 宿主，持有其他图纸），禁止按平台名批量杀进程；只 kill `cad_pool_discover` 确认的目标 PID。
- **双 CAD 按键串窗**：`send_esc` 的 `SendKeys` 经目标 CAD `HWND`/进程激活校验后才发送；无法确认前台窗口时直接返回失败（`error`），宁可不发也不打到别的窗口。
- **0 图纸态**：任何 eval 都会报 `No open document`，`Documents.Add()` 从 0 文档态不可靠；唯一可靠恢复是 `open_cad` 重启 CAD（新进程约 46s 就绪且自带 Drawing1）。
- **COM busy 是瞬时故障**（~45s 自愈）：预检先等 45s 重试一次；仍失败再走 open_cad 重连 / 按 PID kill 重启的持久恢复阶梯。
- **运行态记录**：`status.json` 含 `window_24h` / `window_7d` 完成/失败/重试/partial/子失败计数；子失败写在 `tasks/done/*.task` 的 `partial` + `sub_failures` + `sub_failure_count`。

## 最佳实践

1. **开发前**：运行 `make sync` 同步最新代码
2. **提交前**：运行 `make lint-staged` 检查暂存文件
3. **推送前**：使用 `./push-pkg.sh --lint` 确保代码质量
4. **定期维护**：运行 `make all` 执行所有检查
5. **查看状态**：运行 `make status` 了解项目状态

## 支持

如有问题，请检查：
1. 日志文件（`logs/` 目录）
2. Git钩子状态（`.git/hooks/`）
3. 定时任务状态（`crontab -l`）