# TradeHub

这是一个现代化的电商项目，采用前后端分离架构。

## 🏗️ 项目架构

### 后端 (Backend)

- **框架**: Django 6.0+
- **API**: Django Ninja 1.6+
- **数据库**: SQLite (开发环境)
- **依赖管理**: uv

### 前端 (Frontend)

- **框架**: Vue 3 + TypeScript 5
- **构建工具**: Vite
- **状态管理**: Pinia
- **路由**: Vue Router
- **UI 框架**: Tailwind CSS
- **依赖管理**: pnpm

## 功能

### 用户管理

- [x] 多用户注册
- [x] 退出登录
- [x] 个人中心
- [x] 收货地址
- [x] 管理员登录

### 商品管理

- [x] 商品浏览
- [x] 商品详情
- [x] 商品评论
- [x] 商品搜索
- [x] 商品分类
- [x] 商品排序
  - [x] 按销量
  - [x] 按价格
  - [x] 按上架时间
- [x] 新品上架

### 订单管理

- [x] 购物车
- [x] 订单状态跟踪
  - [x] 待支付、已支付
  - [x] 待发货、待收货
  - [x] 完成
- [x] 退货流程
  - [x] 申请退货
  - [x] 退货审核
  - [x] 退货完成
- [x] 微信支付
- [ ] 支付宝支付
- [x] 退款

### 高级功能

- [x] 商品收藏
- [x] 优惠券
- [x] 微信扫码登录
- [ ] 商品筛选
  - [x] 价格区间
  - [x] 是否可用优惠券

## 🚀 快速开始

### 1. 安装依赖

```bash
# 运行设置脚本
chmod +x setup.sh
./setup.sh
```

### 2. 启动开发环境

```bash
# 运行开发启动脚本
chmod +x start-dev.sh
./start-dev.sh
```

或者手动启动：

```bash
# 启动后端
cd backend
python manage.py runserver

# 启动前端（新终端）
pnpm dev
```

### 3. 访问应用

- 前端应用: <http://localhost:5173>
- 后端 API: <http://localhost:8000/api/>
- 管理后台: <http://localhost:8000/admin/>

## 📁 项目结构

```text
tradehub/
├── backend/                # Django 后端
│   ├── manage.py
│   ├── tradehub/           # Django 项目配置
│   ├── shop/               # 商品管理应用
│   ├── cart/               # 购物车应用
│   ├── favorites/          # 商品收藏应用
│   └── orders/             # 订单管理应用
├── frontend/               # Vue 前端源码
│   ├── views/              # 页面组件
│   ├── stores/             # Pinia 状态管理
│   ├── api/                # API 客户端
│   └── router/             # 路由配置
├── package.json            # 前端依赖
├── pyproject.toml          # 后端依赖
└── vite.config.ts          # Vite 配置
```

## 🔧 API 端点

### 商品管理

- `GET /api/categories/` - 获取商品分类列表（含分类下可用商品数 `product_count`）
- `GET /api/products/` - 获取商品列表（支持 `search`、`category`、`ordering`、`page`、`min_price`、`max_price`、`coupon_eligible` 查询参数；`ordering` 支持 `price`、`-price`、`sold_count`、`-sold_count`、`created`、`-created`）
- `GET /api/products/search/?q={keyword}` - 商品搜索（支持 `category`、`ordering`、`page`、`min_price`、`max_price`、`coupon_eligible` 查询参数；`ordering` 支持 `price`、`-price`、`sold_count`、`-sold_count`、`created`、`-created`）
- `GET /api/products/new-arrivals/?limit=6` - 获取新品列表（按上架时间倒序，`limit` 范围 `1-50`）
- `GET /api/products/{id}/` - 获取商品详情
- `GET /api/products/by_category/?category={slug}` - 按分类获取商品列表（支持 `ordering`、`page`、`min_price`、`max_price`、`coupon_eligible` 查询参数）
- `GET /api/products/{id}/comments/` - 获取商品评论列表
- `POST /api/products/{id}/comments/` - 发表商品评论（`author_name`、`rating`、`content`）

### 购物车

- `GET /api/cart/` - 获取购物车内容
- `POST /api/cart/add/{product_id}/` - 添加商品到购物车
- `POST /api/cart/remove/{product_id}/` - 从购物车移除商品
- `POST /api/cart/clear/` - 清空购物车

### 商品收藏

- `GET /api/favorites/` - 获取收藏列表
- `POST /api/favorites/add/{product_id}/` - 添加商品到收藏
- `POST /api/favorites/remove/{product_id}/` - 从收藏移除商品
- `POST /api/favorites/toggle/{product_id}/` - 切换收藏状态
- `POST /api/favorites/clear/` - 清空收藏

### 订单管理

- `POST /api/orders/create/` - 创建订单（支持可选 `coupon_code`）
- `GET /api/orders/` - 获取订单列表（支持 `email` 查询参数）
- `GET /api/orders/{order_id}/` - 获取订单详情（含 `subtotal_cost`、`discount_amount`、`coupon_code`）
- `GET /api/orders/{order_id}/tracking/` - 获取订单状态时间线
- `POST /api/orders/{order_id}/status/` - 更新订单状态（按流程流转）
- `GET /api/orders/coupons/` - 获取优惠券列表（管理员返回全部，普通用户仅返回启用中的优惠券）
- `POST /api/orders/coupons/create/` - 创建优惠券（管理员）
- `POST /api/orders/coupons/{coupon_id}/update/` - 更新优惠券（管理员）
- `POST /api/orders/coupons/validate/` - 校验优惠券并返回折扣金额（`code`、`amount`）
- `GET /api/orders/{order_id}/returns/` - 获取订单退货申请列表
- `POST /api/orders/{order_id}/returns/` - 提交退货申请（仅已送达订单）
- `GET /api/orders/returns/` - 获取退货申请列表（支持 `email`、`order_id` 查询参数）
- `GET /api/orders/returns/{return_id}/` - 获取退货申请详情
- `POST /api/orders/returns/{return_id}/status/` - 更新退货申请状态（按流程流转：`requested -> reviewing -> approved/rejected -> received -> completed`）

### 支付管理

- `POST /api/orders/{order_id}/wechat-pay/create/` - 创建微信支付会话（仅待支付订单）
- `GET /api/orders/{order_id}/wechat-pay/status/` - 查询微信支付状态
- `POST /api/orders/{order_id}/wechat-pay/confirm/` - 模拟微信支付成功回调（开发环境）
- `POST /api/orders/{order_id}/refund/create/` - 创建退款会话（仅已支付订单）
- `GET /api/orders/{order_id}/refund/status/` - 查询退款状态
- `POST /api/orders/{order_id}/refund/confirm/` - 模拟退款成功回调（开发环境）

### 用户认证

- `POST /api/auth/register/` - 用户注册（支持多个不同账号）
- `POST /api/auth/logout/` - 用户退出登录
- `POST /api/auth/admin/login/` - 管理员登录（仅 staff/superuser 账号）
- `GET /api/auth/admin/status/` - 查询管理员登录状态
- `POST /api/auth/admin/logout/` - 管理员退出登录
- `POST /api/auth/profile/` - 获取个人中心资料（`username`）
- `POST /api/auth/profile/update/` - 更新个人资料（`username`、`current_password`、`email`、`first_name`、`last_name`）
- `GET /api/auth/addresses/?username={username}` - 获取收货地址列表
- `POST /api/auth/addresses/` - 新增收货地址（`username`、`current_password`、`recipient_name`、`phone`、`province`、`city`、`district`、`address_line`、`postal_code`、`is_default`）
- `POST /api/auth/addresses/{address_id}/update/` - 更新收货地址（`username`、`current_password` + 可选地址字段）
- `POST /api/auth/addresses/{address_id}/delete/` - 删除收货地址（`username`、`current_password`）
- `POST /api/auth/addresses/{address_id}/default/` - 设置默认收货地址（`username`、`current_password`）
- `POST /api/auth/scan-login/session/` - 创建微信扫码登录会话（`provider` 固定 `wechat`，可省略）
- `GET /api/auth/scan-login/status/{session_id}/` - 查询微信扫码登录状态
- `POST /api/auth/scan-login/confirm/` - 移动端确认微信扫码（`session_id`、`provider=wechat`、`username`、`password`）
- `POST /api/auth/scan-login/complete/` - PC端完成微信扫码登录（`session_id`、`provider=wechat`、`login_ticket`）

## 🛠️ 开发指南

### 后端开发

```bash
cd backend
python manage.py makemigrations  # 创建迁移
python manage.py migrate         # 应用迁移
python manage.py createsuperuser # 创建管理员
```

### 前端开发

```bash
pnpm dev      # 启动开发服务器
pnpm build    # 构建生产版本
pnpm lint     # 代码检查
pnpm type-check # 类型检查
```

## 📦 部署

### 后端部署

1. 设置生产环境变量
2. 配置数据库
3. 收集静态文件: `python manage.py collectstatic`
4. 使用 Gunicorn 或 uWSGI 运行 Django

### 前端部署

1. 构建生产版本: `pnpm build`
2. 部署 `dist/` 目录到静态文件服务器
3. 配置反向代理到后端 API

## 🔒 环境变量

后端需要以下环境变量：

- `SECRET_KEY`: Django 密钥
- `DEBUG`: 调试模式 (生产环境设为 False)
- `ALLOWED_HOSTS`: 允许的主机列表

## 📝 许可证

MIT License
