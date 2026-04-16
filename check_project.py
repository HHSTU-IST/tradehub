import os
import sys

# 检查 Python 环境
print("Python 版本:", sys.version)
print("Python 路径:", sys.executable)

# 检查 Django
try:
    import django

    print("✅ Django 版本:", django.VERSION)
except ImportError:
    print("❌ Django 未安装")

# 检查 Django REST Framework
try:
    import rest_framework

    print("✅ Django REST Framework 已安装")
except ImportError:
    print("❌ Django REST Framework 未安装")

# 检查项目文件
print("\n📁 项目结构检查:")
base_dir = os.path.dirname(os.path.abspath(__file__))

check_files = [
    "pyproject.toml",
    "package.json",
    "vite.config.ts",
    "backend/manage.py",
    "backend/tradehub/settings.py",
    "backend/shop/serializers.py",
    "frontend/main.ts",
    "frontend/App.vue",
]

for file in check_files:
    path = os.path.join(base_dir, file)
    if os.path.exists(path):
        print(f"✅ {file}")
    else:
        print(f"❌ {file} - 不存在")

print("\n🔧 建议:")
print("1. 安装 Python 依赖: uv pip install -e .")
print("2. 安装前端依赖: pnpm install")
print("3. 运行 Django 迁移: cd backend && python manage.py migrate")
print("4. 启动开发服务器: ./start-dev.sh")
