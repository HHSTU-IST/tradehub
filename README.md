# TradeHub

这是一个现代化的电商项目，采用前后端分离架构。

## 🏗️ 项目架构

### 后端 (Backend)

- **语言/框架**: Go 1.27 + gin
- **ORM**: GORM（仅支持 SQLite）
- **认证**: JWT 双令牌（访问/刷新）+ 服务端会话（购物车/收藏/管理员态，
  存于 `app_session` 表，HttpOnly Cookie）
- **代码位置**: `server/`，入口 `cmd/server`，按 shop / cart / favorites / orders / users
  五个域切分 `handler` 与 `service` 包

### 前端 (Frontend)

- **框架**: React 19 + TypeScript
- **构建工具**: Vite
- **状态管理**: Zustand
- **路由**: React Router v7
- **UI 框架**: Tailwind CSS 4
- **依赖管理**: pnpm
- **代码位置**: `web/`

### 目录总览

```text
tradehub/
├── server/                 # Go 后端（gin）
│   ├── cmd/server/         # 入口
│   ├── assets/             # 内置资源（常见弱口令黑名单，供密码校验）
│   └── internal/           # config / model / database / service / handler / middleware / auth / session
├── web/                    # React 前端（Vite + TS）
│   └── src/                # api / stores / pages / App
├── data/                   # 运行数据：db.sqlite3、media/
├── contracts/              # OpenAPI 契约基线（迁移验收唯一基准）
└── scripts/                # 开发辅助脚本
```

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

### 环境要求

- Go 1.27+（依赖拉取慢时建议配置国内模块代理：`go env -w GOPROXY=https://goproxy.cn,direct`）
- Node.js 20+ 与 pnpm

### 1. 安装依赖

```bash
cd web && pnpm install
```

### 2. 启动开发环境

```bash
./scripts/start-dev.sh
```

或者手动启动：

```bash
# 启动 Go 后端（:8080）
go run ./cmd/server   # 在 server/ 目录下

# 启动 React 前端（:5174，代理 /api 与 /media 到 :8080）
cd web && pnpm dev
```

### 3. 访问应用

- 前端应用: <http://localhost:5174>
- 后端 API: <http://localhost:8080/api/>
- 健康检查: <http://localhost:8080/healthz>

## 🔧 API 端点

全部端点挂于 `/api/` 前缀下，响应结构与 `contracts/openapi.baseline.json`
契约基线逐字段一致。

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

### 后端

```bash
cd server
go run ./cmd/server        # 启动（默认端口 :8080）
go test ./...              # 契约测试：gin 路由与 OpenAPI 基线逐操作比对
gofmt -l . && go vet ./... # 格式化与静态检查
```

### 前端

```bash
cd web
pnpm dev                   # 开发服务器（:5174，代理到 :8080）
pnpm build                 # 类型检查 + 生产构建
```

## 📦 部署

### 后端

1. 构建二进制: `cd server && go build -o tradehub ./cmd/server`
2. 设置环境变量（见下）
3. 直接运行二进制，SQLite 无需额外服务（Go 后端目前仅支持 SQLite，`DB_ENGINE` 设为其他值会拒绝启动）

### 前端

1. 构建生产版本: `cd web && pnpm build`
2. 部署 `web/dist/` 目录到静态文件服务器
3. 配置反向代理：`/api` 与 `/media` 指向 Go 后端，并把 `TRUSTED_PROXIES` 设为代理地址，
   否则限流会把所有用户视为同一 IP（详见下方环境变量）

## 🔒 环境变量

Go 后端读取以下环境变量（均有开发环境默认值）：

- `PORT`: 监听端口，默认 `8080`
- `SQLITE_PATH`: SQLite 数据库路径，默认 `../data/db.sqlite3`（相对 `server/` 运行目录）
- `MEDIA_ROOT`: 媒体文件根目录，默认 `../data/media`
- `JWT_SECRET`: JWT 签名密钥；未设置时用开发占位值，`GIN_MODE=release` 下若仍用占位值会拒绝启动
- `COOKIE_SECURE`: 置 `1` 时给会话 cookie 与刷新令牌 cookie 加 `Secure` 标志（HTTPS 部署务必开启）
- `TRUSTED_PROXIES`: 逗号分隔的可信代理地址/CIDR（如 `127.0.0.1,10.0.0.0/8`）。默认空＝不信任任何代理、忽略 `X-Forwarded-For`；挂在反向代理后必须设置，否则所有客户端共享同一个限流桶
- 口令类端点按客户端 IP 限流：发凭证的路由（注册/登录/管理员登录/扫码确认）10 次/分钟，密码复核类数据路由（个人资料/收货地址）30 次/分钟，超限返回 429；JSON 请求体上限 1MB
