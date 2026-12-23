# -*- coding: utf-8 -*-
"""
器有所归 - 管理员网页一键启动脚本 (E 角色交付)
================================================
用法：
  python start-web-preview.py            # 默认本地后端联调，打开浏览器
  python start-web-preview.py --no-open  # 只启动服务，不打开浏览器
  python start-web-preview.py --mode mock  # 本地模拟（仍启动服务，页面可切 mock）

三种联调方式（对应手册第 12 页「第二步」）：
  1) 本地模拟：网页切「本地模拟」，不发请求，数据为内置样例，可离线演示排版和按钮。
  2) 云端服务：设置 config.example.json 的 cloud_base，页面切「云端服务」，请求发往 ECS。
  3) 本地识图：默认方式。请求打到本服务，由本地识图程序连接共享底层模型（见 README）。

测试库与正式库分离：默认写 test_qysg.db；正式库用环境变量 QYSG_DB 指定另一个文件。
"""
import os
import sys
import subprocess
import webbrowser
import threading
import time

BASE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("QYSG_PORT", "8901"))
URL = f"http://127.0.0.1:{PORT}/"

# 解析简要参数
args = sys.argv[1:]
no_open = "--no-open" in args
if "--mode" in args:
    try:
        os.environ["QYSG_MODE"] = args[args.index("--mode") + 1]
    except IndexError:
        pass

print("=" * 58)
print("  器有所归 · 管理员网页联调预览")
print("=" * 58)
print(f"  页面地址 : {URL}")
print(f"  联调方式 : {os.environ.get('QYSG_MODE', 'local')}  (local/cloud/mock)")
print(f"  测试库   : {os.environ.get('QYSG_DB', os.path.join(BASE, 'test_qysg.db'))}")
print(f"  演示账号 : admin / 123456")
print("-" * 58)
print("  启动后先在页面右上角看「联调状态」：")
print("    · 绿点「已连接后端」= 可以演示真实借还/幂等去重")
print("    · 黄点「本地模拟」= 离线演示，数据不写库")
print("  验收入口：借还与复核 → 顶部「5 件电流表」演示卡")
print("=" * 58)

if not no_open:
    def open_later():
        time.sleep(1.5)
        webbrowser.open(URL)
    threading.Thread(target=open_later, daemon=True).start()

# 直接把 Flask app 跑起来（前台阻塞）
os.chdir(BASE)
import server
server.init_db()
server.app.run(host="127.0.0.1", port=PORT, debug=False)
