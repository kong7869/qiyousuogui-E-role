# 器有所归 · 简化版三页（登录页 · 学生借用端 · 管理员端）

按 `design.md` v1.0 设计的简化版前端三页。可与小组库「任务4」Flask + SQLite 后端接通；无后端时自动降级为本地离线演示，数据保存在浏览器 `localStorage`，三页共享。

## 文件

| 文件 | 说明 |
|------|------|
| `index.html` | 登录页：账号登录、学生/教师注册、进入原型演示、忘记密码；登录后按角色自动分流并带上登录态 |
| `借用端.html` | 学生借用端：查看库存、借用/归还、拍照确认、专业通道申请、仅本人借用记录、实验室助手 |
| `管理员.html` | 管理员端：借用审批与专业通道审批、库存盘点、借还记录与出入库记录查询导出 |

## 打开方式

**离线演示（无需后端）**：直接用浏览器打开 `index.html` → 点「进入原型演示」→ 选择「进入学生借用端」或「进入管理员端」。数据仅存于本机浏览器 `localStorage`，不写后台。

**联调后端**：启动任务4后端（默认 `127.0.0.1:5000`）与本地桥接服务（默认 `127.0.0.1:8903`，整目录托管本文件夹并透传 `/api/task4/*`），浏览器访问 `http://127.0.0.1:8903/`。

## 演示账号

| 角色 | 账号 | 密码 |
|------|------|------|
| 学生 | `student1` | `123456` |
| 管理员 | `admin` | `123456` |

在登录页用以上账号登录，会自动进入对应端并连接后台；也可不登录，通过「进入原型演示」以离线模式分别进入学生端或管理端。

## 后端接口（经桥接透传 `/api/task4/*`）

登录与账户：`/login`、`/me`、`/account/student-register`、`/account/teacher-register`、`/account/recover`；
库存与借还：`/box/stock/list`、`/apply/submit`、`/apply/my`、`/apply/pending`、`/apply/all`、`/apply/photo/<id>`、`/apply/approve`、`/apply/approve-major`、`/apply/reject`、`/record/list`、`/record/return`、`/record/return-request`、`/admin/stock-flows`；
助手：`/assistant/status`、`/assistant/chat`、`/assistant/image`。

> 本目录仅含前端页面与测试用演示账号，不含任何真实令牌、正式台账或原始题库。
