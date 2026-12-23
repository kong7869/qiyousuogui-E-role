# -*- coding: utf-8 -*-
"""
器有所归 - 管理员网页联调后端 (E 角色交付)
================================================
Flask + SQLite 本地测试服务。功能：
  1. 静态托管「管理员网页.html」
  2. 提供台账/识别/借还/流水/差异/资料/题库等 REST API
  3. 用 SQLite 唯一约束 + 事务实现「同一笔借出/归还只记一次」的幂等去重
  4. 内置验收演示数据：A-01 电流表 5 件 → 借 2 → 还 1 → 还 1 → 重复提交仍为 5

启动：python server.py  （默认 http://127.0.0.1:8901）
测试库与正式库分离：默认写 test_qysg.db，可通过环境变量 QYSG_DB 指定。
"""
import os
import sqlite3
import datetime
from flask import Flask, jsonify, request, send_from_directory

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("QYSG_DB", os.path.join(BASE, "test_qysg.db"))
HTML_FILE = "管理员网页.html"

app = Flask(__name__, static_folder=None)


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """建表 + 灌入验收演示数据（幂等，重复启动不重复插入）。"""
    conn = db()
    c = conn.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS catalog (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, alias TEXT, box TEXT, photos INTEGER DEFAULT 0, status TEXT DEFAULT 'human'
    );
    CREATE TABLE IF NOT EXISTS stock (
        item TEXT NOT NULL, box TEXT NOT NULL, qty INTEGER NOT NULL,
        book INTEGER NOT NULL, photo_time TEXT,
        PRIMARY KEY (item, box)
    );
    -- 操作流水：op_id 唯一约束是幂等去重的核心
    CREATE TABLE IF NOT EXISTS operations (
        op_id TEXT PRIMARY KEY,            -- 前端 crypto.randomUUID() 生成，重试沿用
        type TEXT NOT NULL,                -- 借出 / 归还 / 补登 / 更正
        item TEXT NOT NULL, box TEXT NOT NULL,
        qty_change INTEGER NOT NULL,       -- 借出为负，归还为正
        balance_before INTEGER NOT NULL,
        balance_after INTEGER NOT NULL,
        owner TEXT, record_id TEXT, time TEXT NOT NULL,
        photo_time TEXT, diff INTEGER DEFAULT 0, note TEXT
    );
    CREATE TABLE IF NOT EXISTS recognition (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT, cat TEXT, box TEXT, qty INTEGER, region TEXT,
        source TEXT, confirmed INTEGER DEFAULT 0, photo TEXT
    );
    CREATE TABLE IF NOT EXISTS batches (
        id TEXT PRIMARY KEY, box TEXT, time TEXT, count TEXT, owner TEXT, type TEXT, done INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS verify_notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT, op_type TEXT, note TEXT, time TEXT
    );
    """)
    # 只灌一次演示数据
    if c.execute("SELECT COUNT(*) n FROM stock").fetchone()["n"] == 0:
        c.executemany(
            "INSERT INTO stock(item,box,qty,book,photo_time) VALUES(?,?,?,?,?)",
            [
                ("电流表", "A-01", 5, 5, now()),
                ("电压表", "A-01", 1, 1, now()),
                ("滑动变阻器", "A-02", 3, 3, now()),
                ("单刀开关", "B-03", 6, 6, now()),
            ],
        )
    if c.execute("SELECT COUNT(*) n FROM catalog").fetchone()["n"] == 0:
        c.executemany(
            "INSERT INTO catalog(name,alias,box,photos,status) VALUES(?,?,?,?,?)",
            [
                ("电流表", "安培表", "A-01", 3, "human"),
                ("电压表", "伏特表", "A-01", 2, "human"),
                ("滑动变阻器", "变阻器", "A-02", 4, "warn"),
                ("单刀开关", "开关", "B-03", 1, "model"),
            ],
        )
    if c.execute("SELECT COUNT(*) n FROM recognition").fetchone()["n"] == 0:
        c.executemany(
            "INSERT INTO recognition(name,cat,box,qty,region,source,confirmed,photo) VALUES(?,?,?,?,?,?,?,?)",
            [
                ("电流表", "电学仪表", "A-01", 2, "[0.12,0.21,0.38,0.65]", "model", 0, "demo_a01.jpg"),
                ("电压表", "电学仪表", "A-01", 1, "[0.45,0.18,0.72,0.62]", "model", 0, "demo_a01.jpg"),
                ("导线（疑似误检）", "导线", "A-01", 1, "[0.78,0.30,0.95,0.58]", "danger", 0, "demo_a01.jpg"),
            ],
        )
    if c.execute("SELECT COUNT(*) n FROM batches").fetchone()["n"] == 0:
        c.executemany(
            "INSERT INTO batches(id,box,time,count,owner,type,done) VALUES(?,?,?,?,?,?,?)",
            [
                ("PK-20261120-01", "A-01", "2026-11-20 10:24", "电流表 2、电压表 1", "admin", "first", 1),
                ("PK-20261122-02", "A-02", "2026-11-22 09:10", "变阻器 3、开关 5", "待确认", "first", 0),
                ("PK-20261115-01", "B-03", "2026-11-15 14:02", "开关 6、导线 12", "admin", "review", 1),
            ],
        )
    conn.commit()
    conn.close()


def rows_to_list(rows):
    return [dict(r) for r in rows]


# ---------------- 页面与配置 ----------------
@app.route("/")
def index():
    return send_from_directory(BASE, HTML_FILE)


@app.route("/api/health")
def health():
    return jsonify({"ok": True, "service": "qysg-admin", "time": now(), "db": os.path.basename(DB_PATH)})


@app.route("/api/mode")
def mode():
    """返回当前联调方式：mock=本地模拟 / cloud=云端服务 / local=本地识图程序。"""
    return jsonify({"mode": os.environ.get("QYSG_MODE", "local"),
                    "cloud_base": os.environ.get("QYSG_CLOUD_BASE", ""),
                    "vision_base": os.environ.get("QYSG_VISION_BASE", "http://127.0.0.1:8902")})


@app.route("/api/state")
def state():
    """一次返回全部状态，供页面渲染。"""
    conn = db()
    data = {
        "catalog": rows_to_list(conn.execute("SELECT * FROM catalog").fetchall()),
        "stock": rows_to_list(conn.execute("SELECT * FROM stock").fetchall()),
        "recognition": rows_to_list(conn.execute("SELECT * FROM recognition").fetchall()),
        "batches": rows_to_list(conn.execute("SELECT * FROM batches").fetchall()),
        "operations": rows_to_list(conn.execute("SELECT * FROM operations ORDER BY time DESC").fetchall()),
    }
    conn.close()
    return jsonify(data)


# ---------------- 借还（幂等，核心验收点） ----------------
@app.route("/api/borrow", methods=["POST"])
def borrow():
    """
    借出。请求体：{op_id, user, item, box, qty}
    幂等：若 op_id 已存在，直接返回已保存结果，不再扣库存、不再写流水。
    """
    d = request.get_json(silent=True) or {}
    op_id = d.get("op_id")
    if not op_id:
        return jsonify({"ok": False, "error": "缺少操作编号 op_id（请用 crypto.randomUUID() 生成）"}), 400
    try:
        qty = int(d.get("qty", 0))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "数量必须为整数"}), 400
    if qty <= 0:
        return jsonify({"ok": False, "error": "借出数量必须大于 0"}), 400

    conn = db()
    try:
        conn.execute("BEGIN IMMEDIATE")  # 事务 + 写锁，防并发重复提交
        existing = conn.execute("SELECT * FROM operations WHERE op_id=?", (op_id,)).fetchone()
        if existing:
            conn.commit()
            return jsonify({"ok": True, "duplicate": True,
                            "message": "该操作编号已处理，返回已保存结果（不重复扣库存）",
                            "balance_after": existing["balance_after"], "operation": dict(existing)})
        row = conn.execute("SELECT qty FROM stock WHERE item=? AND box=?", (d.get("item"), d.get("box"))).fetchone()
        if not row:
            conn.rollback()
            return jsonify({"ok": False, "error": "库存中无此器材/盒位"}), 404
        before = row["qty"]
        if before < qty:
            conn.rollback()
            return jsonify({"ok": False, "error": "库存不足", "available": before, "requested": qty}), 409
        after = before - qty
        conn.execute("UPDATE stock SET qty=? WHERE item=? AND box=?", (after, d.get("item"), d.get("box")))
        conn.execute(
            "INSERT INTO operations(op_id,type,item,box,qty_change,balance_before,balance_after,owner,record_id,time,photo_time,diff,note) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (op_id, "借出", d.get("item"), d.get("box"), -qty, before, after,
             d.get("user", "admin"), d.get("record_id", ""), now(), d.get("photo_time", ""), 0, d.get("note", "")),
        )
        conn.commit()
        return jsonify({"ok": True, "duplicate": False, "balance_after": after,
                        "message": f"借出成功，库存 {before} → {after}"})
    except sqlite3.IntegrityError:
        conn.rollback()
        saved = conn.execute("SELECT * FROM operations WHERE op_id=?", (op_id,)).fetchone()
        return jsonify({"ok": True, "duplicate": True, "message": "幂等拦截：重复请求",
                        "balance_after": saved["balance_after"] if saved else None})
    finally:
        conn.close()


@app.route("/api/return", methods=["POST"])
def ret():
    """
    归还（支持分次）。请求体：{op_id, record_id, item, box, qty}
    每次部分归还是一笔新操作（新 op_id）；重复提交同一笔归还被幂等拦截。
    """
    d = request.get_json(silent=True) or {}
    op_id = d.get("op_id")
    if not op_id:
        return jsonify({"ok": False, "error": "缺少操作编号 op_id"}), 400
    try:
        qty = int(d.get("qty", 0))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "数量必须为整数"}), 400
    if qty <= 0:
        return jsonify({"ok": False, "error": "归还数量必须大于 0"}), 400

    conn = db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        existing = conn.execute("SELECT * FROM operations WHERE op_id=?", (op_id,)).fetchone()
        if existing:
            conn.commit()
            return jsonify({"ok": True, "duplicate": True,
                            "message": "该归还已入账，返回已保存结果（库存不重复增加）",
                            "balance_after": existing["balance_after"], "operation": dict(existing)})
        row = conn.execute("SELECT qty FROM stock WHERE item=? AND box=?", (d.get("item"), d.get("box"))).fetchone()
        if not row:
            conn.rollback()
            return jsonify({"ok": False, "error": "库存中无此器材/盒位"}), 404
        before = row["qty"]
        after = before + qty
        conn.execute("UPDATE stock SET qty=? WHERE item=? AND box=?", (after, d.get("item"), d.get("box")))
        conn.execute(
            "INSERT INTO operations(op_id,type,item,box,qty_change,balance_before,balance_after,owner,record_id,time,photo_time,diff,note) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (op_id, "归还", d.get("item"), d.get("box"), qty, before, after,
             d.get("user", "admin"), d.get("record_id", "归还"), now(), d.get("photo_time", ""), 0, d.get("note", "")),
        )
        conn.commit()
        return jsonify({"ok": True, "duplicate": False, "balance_after": after,
                        "message": f"归还成功，库存 {before} → {after}"})
    except sqlite3.IntegrityError:
        conn.rollback()
        saved = conn.execute("SELECT * FROM operations WHERE op_id=?", (op_id,)).fetchone()
        return jsonify({"ok": True, "duplicate": True, "message": "幂等拦截：重复请求",
                        "balance_after": saved["balance_after"] if saved else None})
    finally:
        conn.close()


# ---------------- 识别框 / 图片质量（E1 + E2 的后端模拟） ----------------
@app.route("/api/vision/recognize", methods=["POST"])
def vision_recognize():
    """模拟识图服务返回检测框（0-1 比例坐标）+ 候选类别。真实联调时替换为本地识图程序或云端服务。"""
    boxes = [
        {"id": 1, "name": "电流表", "cat": "电学仪表", "region": [0.12, 0.21, 0.38, 0.65], "conflict": False},
        {"id": 2, "name": "电压表", "cat": "电学仪表", "region": [0.45, 0.18, 0.72, 0.62], "conflict": False},
        {"id": 3, "name": "导线", "cat": "导线", "region": [0.78, 0.30, 0.95, 0.58], "conflict": True,
         "candidates": ["导线", "电阻"], "reason": "名称碰巧也在目录里，需核对参考图"},
    ]
    return jsonify({"ok": True, "model": "demo-vision", "boxes": boxes, "cost_ms": 850})


@app.route("/api/recognize/confirm", methods=["POST"])
def recognize_confirm():
    """人工确认/改名/删除误检：把识别结果写入确认台账。"""
    d = request.get_json(silent=True) or {}
    conn = db()
    if d.get("action") == "delete":
        conn.execute("DELETE FROM recognition WHERE id=?", (d.get("id"),))
    elif d.get("action") == "add":
        conn.execute("INSERT INTO recognition(name,cat,box,qty,region,source,confirmed,photo) VALUES(?,?,?,?,?,?,?,?)",
                     (d.get("name"), d.get("cat"), d.get("box"), d.get("qty", 1), d.get("region", "[0.2,0.2,0.6,0.6]"),
                      "human", 1, d.get("photo", "")))
    else:
        conn.execute("UPDATE recognition SET name=?,cat=?,qty=?,region=?,source='human',confirmed=1 WHERE id=?",
                     (d.get("name"), d.get("cat"), d.get("qty", 1), d.get("region", "[0.2,0.2,0.6,0.6]"), d.get("id")))
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "message": "识别结果已确认并留存原始判断"})


@app.route("/api/logs")
def logs():
    conn = db()
    rs = rows_to_list(conn.execute("SELECT * FROM operations ORDER BY time DESC").fetchall())
    conn.close()
    return jsonify(rs)


@app.route("/api/diff")
def diff():
    """账实差异：book=拍照时点账面，qty=本次实盘。"""
    conn = db()
    rs = []
    for r in conn.execute("SELECT item,box,qty,book,photo_time FROM stock").fetchall():
        change = r["qty"] - r["book"]
        rs.append({"item": f'{r["box"]} {r["item"]}', "last": r["book"], "now": r["qty"],
                   "book": r["book"], "change": change,
                   "tag": "warn" if change != 0 else "human",
                   "text": f"{change:+d}（待核实）" if change != 0 else "一致"})
    conn.close()
    return jsonify(rs)


@app.route("/api/stock/reset", methods=["POST"])
def stock_reset():
    """重置测试库到验收演示初始状态（电流表 A-01 = 5）。仅用于联调，不碰正式库。"""
    conn = db()
    conn.execute("DELETE FROM operations")
    conn.execute("UPDATE stock SET qty=book WHERE item='电流表' AND box='A-01'")
    conn.execute("UPDATE stock SET qty=5, book=5 WHERE item='电流表' AND box='A-01'")
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "message": "测试库已重置：A-01 电流表 = 5 件，流水清空"})


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("QYSG_PORT", "8901"))
    print("=" * 56)
    print("器有所归 - 管理员网页联调后端")
    print(f"  页面: http://127.0.0.1:{port}/")
    print(f"  健康检查: http://127.0.0.1:{port}/api/health")
    print(f"  测试库: {DB_PATH}")
    print(f"  联调方式: {os.environ.get('QYSG_MODE', 'local')}")
    print("=" * 56)
    app.run(host="127.0.0.1", port=port, debug=False)
