#!/bin/bash

# Trade Hub 开发环境启动脚本（Go 后端 + React 前端）

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

export SQLITE_PATH="${SQLITE_PATH:-$ROOT/data/db.sqlite3}"
export MEDIA_ROOT="${MEDIA_ROOT:-$ROOT/data/media}"

echo "🚀 启动 Trade Hub 开发环境..."

# 启动 Go 后端
echo "🔄 启动 Go 后端服务器 (:8080)..."
(cd server && go run ./cmd/server) &
BACKEND_PID=$!

# 等待后端就绪
for _ in $(seq 1 30); do
    if curl -s -m 1 http://localhost:8080/healthz >/dev/null 2>&1; then
        break
    fi
    sleep 0.5
done

# 启动 React 前端
echo "🔄 启动 React 前端开发服务器 (:5174)..."
(cd web && pnpm dev) &
FRONTEND_PID=$!

echo ""
echo "✅ 开发环境已启动！"
echo "📱 前端地址: http://localhost:5174"
echo "🔧 后端地址: http://localhost:8080"
echo "🗄️  API 地址: http://localhost:8080/api/"
echo ""
echo "按 Ctrl+C 停止所有服务"

trap "echo '正在停止服务...'; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" INT

wait
