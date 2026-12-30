#!/bin/bash

# Trade Hub 项目设置脚本（Go 后端 + React 前端）

set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "🚀 开始设置 Trade Hub 项目..."

# 检查 Go 版本
echo "📋 检查 Go 版本..."
go version || {
    echo "❌ Go 1.27+ 未安装"
    exit 1
}

# 检查 Node.js / pnpm
echo "📋 检查 Node.js 与 pnpm..."
node --version || {
    echo "❌ Node.js 未安装"
    exit 1
}
pnpm --version || {
    echo "❌ pnpm 未安装"
    exit 1
}

# 安装前端依赖
echo "📦 安装前端依赖 (web/)..."
(cd web && pnpm install)

# 编译后端依赖
echo "📦 下载并校验 Go 依赖 (server/)..."
(cd server && go mod download)

# 准备运行数据目录
if [ ! -f data/db.sqlite3 ]; then
    echo "🗄️  未找到 data/db.sqlite3，首次启动时 Go 服务将自动创建"
fi
mkdir -p data/media

echo "✅ 项目设置完成！"
echo ""
echo "🎯 下一步:"
echo "1. 启动开发环境: ./scripts/start-dev.sh"
echo "2. 访问前端: http://localhost:5174"
echo "3. 访问后端 API: http://localhost:8080/api/"
