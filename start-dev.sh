#!/bin/bash

# Trade Hub 开发环境启动脚本

echo "🚀 启动 Trade Hub 开发环境..."

# 启动后端服务器
echo "🔄 启动 Django 后端服务器..."
cd backend
python3 manage.py runserver &
BACKEND_PID=$!
cd ..

# 等待后端启动
sleep 3

# 启动前端开发服务器
echo "🔄 启动 Vue 前端开发服务器..."
pnpm dev &
FRONTEND_PID=$!

# 显示信息
echo ""
echo "✅ 开发环境已启动！"
echo "📱 前端地址: http://localhost:5173"
echo "🔧 后端地址: http://localhost:8000"
echo "🗄️  API 地址: http://localhost:8000/api/"
echo "🎛️  管理后台: http://localhost:8000/admin/"
echo ""
echo "按 Ctrl+C 停止所有服务"

# 捕获 Ctrl+C 信号
trap "echo '正在停止服务...'; kill $BACKEND_PID $FRONTEND_PID; exit" INT

# 等待任意子进程退出
wait
