#!/bin/bash

# @lisp CAD应用云管理系统 - 包推送脚本
# 用法: ./push-pkg.sh <包名> "提交信息" [选项]
# 选项:
#   --check    仅检查（工作区变更 + 未推送提交），不提交、不推送
#   --lint     提交前运行 lint 检查
#   --force    强制推送（--force-with-lease）
#
# 支持的仓库布局（自动判断）:
#   1. 包目录本身是 git 顶层（如 packages/dev-tools、packages/at-pm 这类独立子模块）：
#      只提交该仓库；
#   2. 包目录属于 packages 单仓库（.git 在 packages/）：
#      **只提交该包路径**，不会把其它包的改动一起带进去。
#
# 环境变量:
#   ATLISP_PACKAGES_DIR  包根目录（默认 ~/atlisp/packages，便于测试/换目录）
#   ATLISP_LINT_TOOL     atlisp-lint 路径（默认 ~/atlisp/atlisp-lint/bin/atlisp-lint）

set -euo pipefail

TARGET_DIR="${ATLISP_PACKAGES_DIR:-${HOME}/atlisp/packages}"
TARGET_DIR="${TARGET_DIR%/}"
LINT_TOOL="${ATLISP_LINT_TOOL:-${HOME}/atlisp/atlisp-lint/bin/atlisp-lint}"
CHECK=false
LINT=false
FORCE=false

usage() {
    echo "用法: $0 <包名> \"提交信息\" [选项]"
    echo "选项:"
    echo "  --check    仅检查（工作区变更 + 未推送提交），不提交、不推送"
    echo "  --lint     提交前运行 lint 检查"
    echo "  --force    强制推送（--force-with-lease）"
}

# 解析参数
PKG_NAME=""
COMMIT_MSG=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        --check)
            CHECK=true
            shift
            ;;
        --lint)
            LINT=true
            shift
            ;;
        --force)
            FORCE=true
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            if [ -z "$PKG_NAME" ]; then
                PKG_NAME="$1"
            elif [ -z "$COMMIT_MSG" ]; then
                COMMIT_MSG="$1"
            fi
            shift
            ;;
    esac
done

# 参数检查
if [ -z "$PKG_NAME" ] || [ -z "$COMMIT_MSG" ]; then
    usage
    exit 1
fi

# 允许写成 "at-plot/" 或 "packages/at-plot"
PKG_NAME="${PKG_NAME%/}"
PKG_NAME="${PKG_NAME#packages/}"

PKG_DIR="${TARGET_DIR}/${PKG_NAME}"
if [ ! -d "$PKG_DIR" ]; then
    echo "错误: 包 $PKG_NAME 不存在于 $TARGET_DIR"
    exit 1
fi

# 判断 git 顶层：包目录自己的仓库，还是 packages 单仓库
GIT_TOP="$(git -C "$PKG_DIR" rev-parse --show-toplevel 2>/dev/null || true)"
if [ -z "$GIT_TOP" ]; then
    echo "错误: $PKG_NAME 不在任何 git 仓库中（$PKG_DIR）"
    exit 1
fi

if [ "$GIT_TOP" = "$PKG_DIR" ]; then
    # 布局 1：包目录是独立仓库
    REPO_DIR="$PKG_DIR"
    REL_PATH="."
    LAYOUT="独立仓库"
elif [ "$GIT_TOP" = "$TARGET_DIR" ]; then
    # 布局 2：packages 单仓库
    REPO_DIR="$TARGET_DIR"
    REL_PATH="${PKG_DIR#"${REPO_DIR}"/}"
    LAYOUT="packages 单仓库（只提交 ${REL_PATH}/）"
else
    echo "错误: 无法识别的仓库布局"
    echo "  包目录:        $PKG_DIR"
    echo "  git 顶层:      $GIT_TOP"
    echo "  期望顶层:      $PKG_DIR 或 $TARGET_DIR"
    exit 1
fi

echo "包:      $PKG_NAME"
echo "仓库:    $REPO_DIR"
echo "布局:    $LAYOUT"

# 只关心这个包路径下的变更，其它包的改动不参与提交
changed_files() {
    if [ "$REL_PATH" = "." ]; then
        git -C "$REPO_DIR" status --porcelain
    else
        git -C "$REPO_DIR" status --porcelain -- "$REL_PATH"
    fi
}

PUSH_ONLY=false
HAS_UPSTREAM=false
AHEAD_COUNT=0

if git -C "$REPO_DIR" rev-parse --abbrev-ref --symbolic-full-name '@{u}' >/dev/null 2>&1; then
    HAS_UPSTREAM=true
    # 只数「touch 到这个包路径」的未推送提交：其它包的提交不算
    AHEAD_COUNT="$(git -C "$REPO_DIR" rev-list --count '@{u}..HEAD' -- "$REL_PATH" 2>/dev/null || echo 0)"
    AHEAD_COUNT="${AHEAD_COUNT:-0}"
    TOTAL_AHEAD="$(git -C "$REPO_DIR" rev-list --count '@{u}..HEAD' 2>/dev/null || echo 0)"
    TOTAL_AHEAD="${TOTAL_AHEAD:-0}"
    OTHER_AHEAD=$((TOTAL_AHEAD - AHEAD_COUNT))
    if [ "$OTHER_AHEAD" -gt 0 ]; then
        echo "提示: 仓库里另有 ${OTHER_AHEAD} 个其它包的未推送提交；push 会一并推送"
    fi
fi

if [ -z "$(changed_files)" ]; then
    if [ "$AHEAD_COUNT" -gt 0 ]; then
        # 包已经提交过、只是还没推：没有新变更也要能推送
        echo "工作区没有新变更；该包有 ${AHEAD_COUNT} 个未推送提交，只执行 pull/push"
        PUSH_ONLY=true
    else
        echo "没有需要提交的更改"
        exit 0
    fi
fi

# 运行 lint 检查（只对本次要提交的改动做）
if [ "$LINT" = true ] && [ "$PUSH_ONLY" = false ]; then
    echo "运行 lint 检查..."
    if [ ! -x "$LINT_TOOL" ]; then
        echo "错误: 找不到 lint 工具 $LINT_TOOL（可用 ATLISP_LINT_TOOL 指定）"
        exit 1
    fi
    if ! "$LINT_TOOL" --src "$PKG_DIR"; then
        echo "错误: lint 检查失败，请修复后再推送"
        exit 1
    fi
fi

# 仅检查模式
if [ "$CHECK" = true ]; then
    if [ "$PUSH_ONLY" = true ]; then
        echo "检查模式 - 包 $PKG_NAME 没有工作区变更，但有 ${AHEAD_COUNT} 个未推送提交:"
        git -C "$REPO_DIR" log --oneline '@{u}..HEAD' -- "$REL_PATH"
    else
        echo "检查模式 - 包 $PKG_NAME 有以下变更:"
        changed_files
    fi
    exit 0
fi

# 拉取最新代码（没有 upstream 时跳过，不阻塞首次推送）
if [ "$HAS_UPSTREAM" = true ]; then
    echo "拉取最新代码..."
    if ! git -C "$REPO_DIR" pull; then
        echo "错误: pull 失败，请手动解决冲突后重试"
        exit 1
    fi
else
    echo "提示: $REPO_DIR 没有 upstream，跳过 pull"
fi

if [ "$PUSH_ONLY" = false ]; then
    # 添加变更：只 add 这个包，别的包即使有改动也不会被带进来
    echo "添加变更..."
    if [ "$REL_PATH" = "." ]; then
        git -C "$REPO_DIR" add -A .
    else
        git -C "$REPO_DIR" add -A -- "$REL_PATH"
    fi

    if [ -z "$(git -C "$REPO_DIR" diff --cached --name-only -- "$REL_PATH" 2>/dev/null || true)" ]; then
        echo "没有需要提交的更改（暂存区为空）"
        exit 0
    fi

    # 提交：用 pathspec 再限定一次，避免索引里已有的其它暂存改动混入提交
    echo "提交变更..."
    if [ "$REL_PATH" = "." ]; then
        git -C "$REPO_DIR" commit -m "$COMMIT_MSG" -- .
    else
        git -C "$REPO_DIR" commit -m "$COMMIT_MSG" -- "$REL_PATH"
    fi
fi

# 推送
echo "推送到远程仓库..."
if [ "$FORCE" = true ]; then
    if git -C "$REPO_DIR" push --force-with-lease; then
        echo "推送成功（强制，--force-with-lease）"
    else
        echo "错误: 推送失败"
        exit 1
    fi
else
    if git -C "$REPO_DIR" push; then
        echo "推送成功"
    else
        echo "错误: 推送失败，可能需要先拉取最新代码"
        echo "提示: 使用 --force 选项强制推送（--force-with-lease）"
        exit 1
    fi
fi
