---
name: push-pkg
description: "推送包更改到 gitee。触发词：推送包、push pkg、发布包"
---

# 推送包更改

使用根目录的 `push-pkg.sh` 脚本提交/推送指定包的改动。

## 用法

```sh
cd ~/atlisp
./push-pkg.sh <包名> "提交信息" [--check] [--lint] [--force]
```

## 示例

```sh
./push-pkg.sh at-block "feat: 添加块属性批量修改功能"
./push-pkg.sh base "fix: 修复编码问题" --lint
./push-pkg.sh at-plot "fix: 块图框识别降级" --check   # 只看变更，不提交
```

## 仓库布局（脚本自动识别）

- **`packages/` 单仓库**（多数包）：`.git` 在 `packages/`，脚本只 `git add` 并提交
  `<包名>/` 路径，**其它包的改动、甚至已暂存的改动都不会被带进这次提交**；
- **独立仓库**（`dev-tools/`、`at-pm/` 等包目录自带 `.git`）：按该包自己的仓库提交。

## 选项

| 选项 | 说明 |
|---|---|
| `--check` | 只显示该包的变更/未推送提交，不提交、不推送 |
| `--lint` | 先跑 `atlisp-lint --src <包目录>`，失败则中止 |
| `--force` | 强制推送（`--force-with-lease`，不会覆盖别人新推的提交） |

## 环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `ATLISP_PACKAGES_DIR` | `~/atlisp/packages` | 包根目录（测试/换目录时用） |
| `ATLISP_LINT_TOOL` | `~/atlisp/atlisp-lint/bin/atlisp-lint` | lint 工具路径 |

## 注意事项

- 提交信息习惯用 `feat:` / `fix:` / `update` / `sync sub` 前缀
- `.gitignore` 已忽略编译产物 `.fas`、`.zelx`、`*-whole.lsp`、`*.shx`
- 包已经提交但还没推时也可以运行脚本：没有工作区变更会跳过 commit，直接 pull/push
- 单仓库里如果还有其它包的未推送提交，脚本会提示，push 时会被一并推送
- 脚本只改包内容；`packages/` 子模块指针、根仓库文件仍需在对应仓库单独提交
