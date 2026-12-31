#!/usr/bin/env bash
# Initialize manifest metadata only. The A16 source tree and build tools stay untouched.
set -euo pipefail
manifest=$(cd "$(dirname "$0")/.." && pwd -P)
target="$(dirname "$manifest")/source-17"
if [[ $(git -C "$manifest" branch --show-current) != arkui-17.0 ]] ||
   [[ -n $(git -C "$manifest" status --porcelain) ]]; then
    echo '请先在干净的 arkui-17.0 清单分支上提交已验证的变更。' >&2
    exit 1
fi
"$manifest/development/check-manifest.py"
if [[ -L "$target" ]] || [[ -e "$target" && ! -d "$target" ]]; then
    echo "拒绝使用链接或非目录路径 $target" >&2
    exit 1
fi
url=$(python3 -c 'from pathlib import Path; import sys; print(Path(sys.argv[1]).as_uri())' "$manifest")
mkdir -p "$target"
cd "$target"
if [[ -e .repo || -L .repo ]]; then
    if [[ -L .repo || ! -f .repo/manifests.git/config ]] ||
       [[ $(git config --file .repo/manifests.git/config --get remote.origin.url) != "$url" ]]; then
        echo '已有其他清单或初始化不完整，保留现状。' >&2
        exit 1
    fi
elif [[ -n $(ls -A) ]]; then
    echo '目标目录非空，已停止。' >&2
    exit 1
fi
repo init -u "$url" -b arkui-17.0 --git-lfs --depth=1 --no-clone-bundle --platform=linux </dev/null
"$manifest/development/check-manifest.py" --source "$target"
echo "清单已就绪 $target，本次未同步项目源码。"
