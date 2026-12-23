# 器有所归 · E 角色交付包（页面交互、联调与部署）

> 对应《器有所归》小组协作手册 E 角色任务：页面交互、前后端联调与部署。
> 仓库已公开，仅包含**测试样例与占位配置**，不含任何真实令牌或正式台账。

## 目录结构

```
.
├── 器有所归_E角色_任务报告.docx        # E 角色任务报告
├── 器有所归_E角色_联调部署文档.docx    # 联调与部署文档
└── 网页联调包/
    ├── 管理员网页.html                # 补全后的管理员网页原型（含 SVG 识别框、canvas 质检）
    ├── server.py                      # Flask + SQLite 联调后端（幂等借还 REST API）
    ├── start-web-preview.py           # 一键启动本地联调预览
    ├── config.example.json            # 配置样例（复制为 config.json 后填写）
    └── test_qysg.db                   # 联调测试库（与正式库分离）
```

## 快速开始

需要 Python 3 与 Flask（`pip install flask`）。

```bash
cd 网页联调包
python start-web-preview.py
```

打开 http://127.0.0.1:8901/ ，演示账号 `admin` / `123456`。

- `python start-web-preview.py --no-open`：只启动服务，不自动打开浏览器
- `python start-web-preview.py --mode mock`：本地模拟模式（离线演示排版与按钮，不写库）

启动后看页面右上角「联调状态」：
- 绿点「已连接后端」：可演示真实借还、幂等去重
- 黄点「本地模拟」：离线演示，数据不落库

## 三种联调方式（对应手册第 12 页「第二步」）

| 方式 | 说明 |
|------|------|
| 本地模拟 | 网页切「本地模拟」，不发请求，使用内置样例，可离线演示 |
| 云端服务 | 填 `config.json` 的 `cloud_base`，网页切「云端服务」，请求发往 ECS |
| 本地识图 | 默认方式，请求打到本服务，由本地识图程序连接共享底层模型 |

> 云端 ECS 地址与访问令牌需向负责人另行获取；下载本仓库不会自动获得访问权限。
> **请勿把真实 token 写入 `config.json` 并提交到公开仓库。**

## 后端 API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 健康检查 |
| GET | `/api/mode` | 当前联调模式 |
| GET | `/api/state` | 库存与状态 |
| POST | `/api/borrow` | 借出（需 `op_id`，幂等） |
| POST | `/api/return` | 归还（需 `op_id`，幂等） |
| POST | `/api/vision/recognize` | 识图识别 |
| POST | `/api/recognize/confirm` | 教师纠错确认 |
| GET | `/api/logs` | 借还流水 |
| GET | `/api/diff` | 账实差异 |
| POST | `/api/stock/reset` | 重置测试库存 |

**幂等设计**：`/api/borrow` 与 `/api/return` 使用 `op_id` 做唯一约束 + `BEGIN IMMEDIATE` 事务；重复提交同一 `op_id` 返回 `ok:true, duplicate:true`，库存不变、不产生重复流水。

## 验收演示（对应手册第 10 页 E 验收）

入口：借还与复核 → 顶部「5 件电流表」演示卡（A-01，初始 5 件）。

1. 学生申请借 2 件 → 库存 5 → 3
2. 老师确认借出 → 库存保持 3（后台校验）
3. 重复提交同一借出 `op_id` → 库存仍为 3，不产生重复流水
4. 分两次各还 1 件 → 库存 4、5
5. 重复提交最后一次归还 → 库存仍为 5，仅一笔流水
6. 最终流水 3 笔

> 所有数据均为测试样例，不得写入正式台账。正式库可用环境变量 `QYSG_DB` 指定另一个文件，与 `test_qysg.db` 分离。
