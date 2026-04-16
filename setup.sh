#!/bin/bash

# Trade Hub 项目设置脚本

echo "🚀 开始设置 Trade Hub 项目..."

# 检查 Python 版本
echo "📋 检查 Python 版本..."
python3 --version || {
    echo "❌ Python 3 未安装"
    exit 1
}

# 检查 Node.js 版本
echo "📋 检查 Node.js 版本..."
node --version || {
    echo "❌ Node.js 未安装"
    exit 1
}

# 安装 Python 依赖
echo "📦 安装 Python 依赖..."
cd backend
if command -v uv &>/dev/null; then
    echo "使用 uv 安装依赖..."
    uv pip install -e ..
else
    echo "使用 pip 安装依赖..."
    pip install -e ..
fi
cd ..

# 安装 Node.js 依赖
echo "📦 安装 Node.js 依赖..."
if command -v pnpm &>/dev/null; then
    echo "使用 pnpm 安装依赖..."
    pnpm install
else
    echo "❌ 未找到 pnpm 包管理器"
    exit 1
fi

# Django 数据库迁移
echo "🗄️  Django 数据库迁移..."
cd backend
python3 manage.py makemigrations
python3 manage.py migrate

# 创建超级用户（可选）
echo "👤 是否创建超级用户？ (y/n)"
read -r response
if [[ "$response" == "y" || "$response" == "Y" ]]; then
    python3 manage.py createsuperuser
fi
cd ..

echo "✅ 项目设置完成！"
echo ""
echo "🎯 下一步:"
echo "1. 启动后端: cd backend && python3 manage.py runserver"
echo "2. 启动前端: pnpm dev"
echo "3. 访问前端: http://localhost:5173"
echo "4. 访问后端 API: http://localhost:8000/api/"
echo "5. 访问 Django 管理后台: http://localhost:8000/admin/"
