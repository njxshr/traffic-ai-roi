#!/usr/bin/env bash
set -euo pipefail

REPO_URL="${1:-https://github.com/njxshr/traffic-ai-roi.git}"

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git init
fi

git branch -M main

if git remote get-url origin >/dev/null 2>&1; then
  git remote set-url origin "$REPO_URL"
else
  git remote add origin "$REPO_URL"
fi

git add .
if ! git diff --cached --quiet; then
  git commit -m "chore: update traffic GEO agent and ROI calculator site"
fi

echo "正在推送至 $REPO_URL (main)..."
git push -u origin main

echo ""
echo "推送成功！请确保 GitHub 仓库 Settings -> Pages -> Source 已选择 'GitHub Actions'。"
echo "上线访问地址：https://njxshr.github.io/traffic-ai-roi/"
