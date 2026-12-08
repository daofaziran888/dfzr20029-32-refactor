"""摘录清单与收稿流转的持久化仓库。

复制动作本身只发生在浏览器剪贴板；每次复制 settle 后把“本笔回执”同步到这里，
回执与材料都携带源记录编号（``source_ref`` / ``source_label``），
因此切换记录后才完成的旧请求也能查明归属。

人工研判页通过本仓库读取摘录清单、提交唯一正式引用、继续收稿与补校；
正式研判记录仍写入统一的 workbench 仓库（review 模块），两边通过
``formal_review_id`` 互相指向，提交幂等键保证“落库但回执丢失”后可恢复。
"""
from __future__ import annotations

from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import uuid
from datetime import datetime
from typing import Any

from app.scenario_fixtures import (
    DUP_CASE_ID,
    DUP_TEXT,
    FEEDBACK_FIXTURE_IDS,
    JIA_SIGNED_TEXT,
    JIA_YI_CASE_ID,
    JIA_YI_INBOX_REF,
    MARKER_TEXT,
    YI_CORRECTION_TEXT,
)


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def split_paragraphs(text: str) -> list[str]:
    """按真实换行切段；保留空行语义但去掉首尾空白行。"""
    return [line for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]


class ExcerptStore:
    def __init__(self) -> None:
        self.path = Path(os.environ.get("EXCERPT_DB", "runtime/excerpts.sqlite3"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS cases (
                    case_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    inbox_ref TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS materials (
                    id TEXT PRIMARY KEY,
                    case_id TEXT,
                    source_surface TEXT NOT NULL,
                    source_module TEXT NOT NULL,
                    source_ref TEXT NOT NULL UNIQUE,
                    source_label TEXT NOT NULL,
                    inbox_ref TEXT,
                    author TEXT,
                    version_kind TEXT NOT NULL DEFAULT 'original',
                    version_label TEXT,
                    version_no INTEGER NOT NULL DEFAULT 1,
                    title TEXT,
                    text TEXT NOT NULL,
                    paragraphs TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT '待收稿',
                    disposition TEXT NOT NULL DEFAULT 'pending',
                    formal_review_id INTEGER,
                    review_label TEXT,
                    can_supplement INTEGER NOT NULL DEFAULT 1,
                    supplement_owners TEXT NOT NULL DEFAULT '[]',
                    copy_count INTEGER NOT NULL DEFAULT 0,
                    last_receipt_id TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS receipts (
                    id TEXT PRIMARY KEY,
                    material_id TEXT,
                    source_ref TEXT NOT NULL,
                    source_label TEXT,
                    request_token TEXT,
                    outcome TEXT NOT NULL,
                    channel TEXT,
                    surface TEXT,
                    detail TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS supplements (
                    id TEXT PRIMARY KEY,
                    material_id TEXT NOT NULL,
                    author TEXT,
                    text TEXT NOT NULL,
                    review_id INTEGER,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS intake_ops (
                    idempotency_key TEXT PRIMARY KEY,
                    case_id TEXT,
                    material_id TEXT,
                    review_id INTEGER,
                    response_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
        self._seed()

    def connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    # ------------------------------------------------------------------ seed
    def _seed(self) -> None:
        """写入甲/乙同案、格式标记样例与相同原文两笔的固定材料。"""
        seeds_cases = [
            (JIA_YI_CASE_ID, "INBOX-0007 登录验证码反馈（甲签 / 乙更正）", JIA_YI_INBOX_REF, "2026-12-07 18:20:00"),
            (DUP_CASE_ID, "相同预测原文的两笔记录", "INBOX-0008/0009", "2026-12-08 08:00:00"),
        ]
        seeds_materials = [
            {
                "id": "EX-0001",
                "case_id": JIA_YI_CASE_ID,
                "source_surface": "feedback",
                "source_module": "feedback",
                "source_ref": f"feedback:{FEEDBACK_FIXTURE_IDS['jia']}",
                "source_label": f"标注记录 #{FEEDBACK_FIXTURE_IDS['jia']}（甲·已签）",
                "inbox_ref": JIA_YI_INBOX_REF,
                "author": "甲",
                "version_kind": "signed",
                "version_label": "甲的已签段（旧版本）",
                "version_no": 1,
                "title": "甲的已签段",
                "text": JIA_SIGNED_TEXT,
                "status": "待收稿",
                "disposition": "pending",
                "supplement_owners": ["甲", "乙"],
                "created_at": "2026-12-07 18:20:00",
                "updated_at": "2026-12-07 18:20:00",
            },
            {
                "id": "EX-0002",
                "case_id": JIA_YI_CASE_ID,
                "source_surface": "feedback",
                "source_module": "feedback",
                "source_ref": f"feedback:{FEEDBACK_FIXTURE_IDS['yi']}",
                "source_label": f"标注记录 #{FEEDBACK_FIXTURE_IDS['yi']}（乙·更正）",
                "inbox_ref": JIA_YI_INBOX_REF,
                "author": "乙",
                "version_kind": "correction",
                "version_label": "乙的更正段（最新版本）",
                "version_no": 2,
                "title": "乙的更正段",
                "text": YI_CORRECTION_TEXT,
                "status": "待收稿",
                "disposition": "pending",
                "supplement_owners": ["甲", "乙"],
                "created_at": "2026-12-08 09:05:00",
                "updated_at": "2026-12-08 09:05:00",
            },
            {
                "id": "EX-0003",
                "case_id": None,
                "source_surface": "feedback",
                "source_module": "feedback",
                "source_ref": f"feedback:{FEEDBACK_FIXTURE_IDS['marker']}",
                "source_label": f"标注记录 #{FEEDBACK_FIXTURE_IDS['marker']}（字面格式标记）",
                "inbox_ref": "INBOX-0007",
                "author": "值班台",
                "version_kind": "original",
                "version_label": "含字面格式标记的历史原文",
                "version_no": 1,
                "title": "字面格式标记反馈",
                "text": MARKER_TEXT,
                "status": "待收稿",
                "disposition": "pending",
                "supplement_owners": ["值班台"],
                "created_at": "2026-12-08 07:30:00",
                "updated_at": "2026-12-08 07:30:00",
            },
            {
                "id": "EX-0004",
                "case_id": DUP_CASE_ID,
                "source_surface": "feedback",
                "source_module": "feedback",
                "source_ref": f"feedback:{FEEDBACK_FIXTURE_IDS['dup_a']}",
                "source_label": f"标注记录 #{FEEDBACK_FIXTURE_IDS['dup_a']}（相同原文·第一笔）",
                "inbox_ref": "INBOX-0008",
                "author": "值班台",
                "version_kind": "original",
                "version_label": "相同预测文字·记录 A",
                "version_no": 1,
                "title": "相同原文第一笔",
                "text": DUP_TEXT,
                "status": "待收稿",
                "disposition": "pending",
                "supplement_owners": ["值班台"],
                "created_at": "2026-12-08 08:10:00",
                "updated_at": "2026-12-08 08:10:00",
            },
            {
                "id": "EX-0005",
                "case_id": DUP_CASE_ID,
                "source_surface": "feedback",
                "source_module": "feedback",
                "source_ref": f"feedback:{FEEDBACK_FIXTURE_IDS['dup_b']}",
                "source_label": f"标注记录 #{FEEDBACK_FIXTURE_IDS['dup_b']}（相同原文·第二笔）",
                "inbox_ref": "INBOX-0009",
                "author": "值班台",
                "version_kind": "original",
                "version_label": "相同预测文字·记录 B",
                "version_no": 1,
                "title": "相同原文第二笔",
                "text": DUP_TEXT,
                "status": "待收稿",
                "disposition": "pending",
                "supplement_owners": ["值班台"],
                "created_at": "2026-12-08 08:12:00",
                "updated_at": "2026-12-08 08:12:00",
            },
        ]
        with closing(self.connect()) as db, db:
            db.executemany(
                "INSERT OR IGNORE INTO cases(case_id,title,inbox_ref,created_at) VALUES(?,?,?,?)",
                seeds_cases,
            )
            for item in seeds_materials:
                db.execute(
                    """
                    INSERT OR IGNORE INTO materials(
                        id,case_id,source_surface,source_module,source_ref,source_label,
                        inbox_ref,author,version_kind,version_label,version_no,title,
                        text,paragraphs,status,disposition,can_supplement,
                        supplement_owners,copy_count,last_receipt_id,created_at,updated_at
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        item["id"], item["case_id"], item["source_surface"], item["source_module"],
                        item["source_ref"], item["source_label"], item["inbox_ref"], item["author"],
                        item["version_kind"], item["version_label"], item["version_no"], item["title"],
                        item["text"], json.dumps(split_paragraphs(item["text"]), ensure_ascii=False),
                        item["status"], item["disposition"], 1,
                        json.dumps(item["supplement_owners"], ensure_ascii=False),
                        0, None, item["created_at"], item["updated_at"],
                    ),
                )

    # ------------------------------------------------------------- serialization
    @staticmethod
    def _material(row: sqlite3.Row, supplements: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        data = dict(row)
        for key in ("paragraphs", "supplement_owners"):
            try:
                data[key] = json.loads(data.get(key) or "[]")
            except (json.JSONDecodeError, TypeError):
                data[key] = []
        data["can_supplement"] = bool(data.get("can_supplement"))
        data["copy_count"] = int(data.get("copy_count") or 0)
        data["version_no"] = int(data.get("version_no") or 1)
        data["formal_review_id"] = data.get("formal_review_id")
        if supplements is not None:
            data["supplements"] = supplements
        return data

    def _supplements_for(self, db: sqlite3.Connection, material_id: str) -> list[dict[str, Any]]:
        rows = db.execute(
            "SELECT * FROM supplements WHERE material_id=? ORDER BY id", (material_id,)
        ).fetchall()
        return [dict(r) for r in rows]

    def list_materials(self, case_id: str | None = None) -> list[dict[str, Any]]:
        with closing(self.connect()) as db:
            if case_id:
                rows = db.execute(
                    "SELECT * FROM materials WHERE case_id=? ORDER BY version_no, id", (case_id,)
                ).fetchall()
            else:
                rows = db.execute("SELECT * FROM materials ORDER BY created_at, id").fetchall()
            return [self._material(r, self._supplements_for(db, r["id"])) for r in rows]

    def get_material(self, material_id: str) -> dict[str, Any] | None:
        with closing(self.connect()) as db:
            row = db.execute("SELECT * FROM materials WHERE id=?", (material_id,)).fetchone()
            return self._material(row, self._supplements_for(db, material_id)) if row else None

    def find_by_source_ref(self, source_ref: str) -> dict[str, Any] | None:
        with closing(self.connect()) as db:
            row = db.execute("SELECT * FROM materials WHERE source_ref=?", (source_ref,)).fetchone()
            return self._material(row) if row else None

    def list_cases(self) -> list[dict[str, Any]]:
        with closing(self.connect()) as db:
            case_rows = db.execute("SELECT * FROM cases ORDER BY created_at").fetchall()
            cases: dict[str, dict[str, Any]] = {dict(c)["case_id"]: dict(c) for c in case_rows}
            # 复制同步可能带来 cases 表未登记的新事项：从材料补齐，保证继续收稿可达。
            for row in db.execute(
                "SELECT DISTINCT case_id FROM materials WHERE case_id IS NOT NULL AND case_id <> ''"
            ):
                cid = row["case_id"]
                if cid not in cases:
                    cases[cid] = {
                        "case_id": cid,
                        "title": f"摘录事项 {cid}",
                        "inbox_ref": None,
                        "created_at": now_text(),
                    }
            result = []
            for case in cases.values():
                materials = [
                    self._material(r, self._supplements_for(db, r["id"]))
                    for r in db.execute(
                        "SELECT * FROM materials WHERE case_id=? ORDER BY version_no, id",
                        (case["case_id"],),
                    ).fetchall()
                ]
                cited = [m for m in materials if m["formal_review_id"]]
                result.append({**case, "materials": materials,
                               "formal_review_id": cited[0]["formal_review_id"] if cited else None})
            return result

    def list_receipts(self, limit: int = 50) -> list[dict[str, Any]]:
        with closing(self.connect()) as db:
            rows = db.execute(
                "SELECT * FROM receipts ORDER BY rowid DESC LIMIT ?", (max(1, min(limit, 500)),)
            ).fetchall()
            return [dict(r) for r in rows]

    def board(self) -> dict[str, Any]:
        return {
            "materials": self.list_materials(),
            "cases": self.list_cases(),
            "receipts": self.list_receipts(),
        }

    # --------------------------------------------------------------- copy sync
    def sync_copy(self, payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        """登记一次复制回执；按源编号幂等挂到同一材料，不同编号绝不串单。"""
        source_ref = str(payload["source_ref"]).strip()
        text = payload.get("text") or ""
        if not source_ref or not text:
            raise ValueError("复制同步缺少 source_ref 或 text")
        ts = now_text()
        receipt_id = payload.get("receipt_id") or f"RCP-{uuid.uuid4().hex[:12]}"
        token = payload.get("request_token") or f"tok-{uuid.uuid4().hex[:12]}"
        with closing(self.connect()) as db, db:
            if payload.get("case_id"):
                db.execute(
                    "INSERT OR IGNORE INTO cases(case_id,title,inbox_ref,created_at) VALUES(?,?,?,?)",
                    (payload["case_id"], payload.get("case_title") or f"摘录事项 {payload['case_id']}",
                     payload.get("inbox_ref"), ts),
                )
            row = db.execute("SELECT * FROM materials WHERE source_ref=?", (source_ref,)).fetchone()
            if row:
                material_id = row["id"]
                # 以本次复制的原文快照为准（历史原文可能更新，但编号不变）。
                db.execute(
                    "UPDATE materials SET text=?, paragraphs=?, updated_at=? WHERE id=?",
                    (text, json.dumps(split_paragraphs(text), ensure_ascii=False), ts, material_id),
                )
            else:
                n = db.execute("SELECT COUNT(*) AS c FROM materials").fetchone()["c"]
                material_id = f"EX-{n + 1:04d}"
                # 极小概率撞号时顺延。
                while db.execute("SELECT 1 FROM materials WHERE id=?", (material_id,)).fetchone():
                    n += 1
                    material_id = f"EX-{n + 1:04d}"
                db.execute(
                    """
                    INSERT INTO materials(
                        id,case_id,source_surface,source_module,source_ref,source_label,
                        inbox_ref,author,version_kind,version_label,version_no,title,
                        text,paragraphs,status,disposition,can_supplement,
                        supplement_owners,copy_count,last_receipt_id,created_at,updated_at
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        material_id, payload.get("case_id"),
                        payload.get("source_surface") or "desk",
                        payload.get("source_module") or payload.get("source_surface") or "triage",
                        source_ref,
                        payload.get("source_label") or source_ref,
                        payload.get("inbox_ref"),
                        payload.get("author"),
                        payload.get("version_kind") or "original",
                        payload.get("version_label"),
                        int(payload.get("version_no") or 1),
                        payload.get("title") or (payload.get("source_label") or source_ref),
                        text, json.dumps(split_paragraphs(text), ensure_ascii=False),
                        "待收稿", "pending", 1,
                        json.dumps([payload.get("author")] if payload.get("author") else [], ensure_ascii=False),
                        0, None, ts, ts,
                    ),
                )
            db.execute(
                "UPDATE materials SET copy_count=copy_count+1, last_receipt_id=? WHERE id=?",
                (receipt_id, material_id),
            )
            db.execute(
                """
                INSERT OR REPLACE INTO receipts(
                    id,material_id,source_ref,source_label,request_token,outcome,channel,
                    surface,detail,created_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    receipt_id, material_id, source_ref, payload.get("source_label"),
                    token, payload.get("outcome") or "success", payload.get("channel") or "clipboard-api",
                    payload.get("surface") or payload.get("source_surface"),
                    payload.get("detail"), ts,
                ),
            )
            material_row = db.execute("SELECT * FROM materials WHERE id=?", (material_id,)).fetchone()
            receipt_row = db.execute("SELECT * FROM receipts WHERE id=?", (receipt_id,)).fetchone()
        return self._material(material_row), dict(receipt_row)

    def register_material(self, *, text: str, source_label: str, source_surface: str,
                          source_module: str, author: str | None = None,
                          case_id: str | None = None, inbox_ref: str | None = None,
                          title: str | None = None) -> dict[str, Any]:
        """登记一段未经过复制同步的受理文本（例如纯文本入口直接提交）。"""
        ts = now_text()
        source_ref = f"{source_module or source_surface}:manual:{uuid.uuid4().hex[:12]}"
        with closing(self.connect()) as db, db:
            n = db.execute("SELECT COUNT(*) AS c FROM materials").fetchone()["c"]
            material_id = f"EX-{n + 1:04d}"
            while db.execute("SELECT 1 FROM materials WHERE id=?", (material_id,)).fetchone():
                n += 1
                material_id = f"EX-{n + 1:04d}"
            db.execute(
                """
                INSERT INTO materials(
                    id,case_id,source_surface,source_module,source_ref,source_label,
                    inbox_ref,author,version_kind,version_label,version_no,title,
                    text,paragraphs,status,disposition,can_supplement,
                    supplement_owners,copy_count,last_receipt_id,created_at,updated_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    material_id, case_id, source_surface, source_module, source_ref, source_label,
                    inbox_ref, author, "original", "纯文本受理", 1, title or source_label,
                    text, json.dumps(split_paragraphs(text), ensure_ascii=False),
                    "待收稿", "pending", 1,
                    json.dumps([author] if author else [], ensure_ascii=False),
                    0, None, ts, ts,
                ),
            )
            row = db.execute("SELECT * FROM materials WHERE id=?", (material_id,)).fetchone()
        return self._material(row)

    # ------------------------------------------------------------- citation
    def mark_citation(
        self,
        material_id: str,
        review_id: int,
        review_label: str,
        case_id: str | None = None,
        retain_siblings: bool = True,
    ) -> dict[str, Any]:
        """把唯一正式引用落到材料上；同案其他材料保留为独立证据。"""
        ts = now_text()
        with closing(self.connect()) as db, db:
            target = db.execute("SELECT * FROM materials WHERE id=?", (material_id,)).fetchone()
            if not target:
                raise KeyError(material_id)
            db.execute(
                "UPDATE materials SET status='已正式引用', disposition='formal', "
                "formal_review_id=?, review_label=?, updated_at=? WHERE id=?",
                (review_id, review_label, ts, material_id),
            )
            retained: list[str] = []
            if retain_siblings and target["case_id"]:
                siblings = db.execute(
                    "SELECT id FROM materials WHERE case_id=? AND id<>?",
                    (target["case_id"], material_id),
                ).fetchall()
                for sib in siblings:
                    db.execute(
                        "UPDATE materials SET status='留存证据', disposition='retained', "
                        "can_supplement=1, updated_at=? WHERE id=?",
                        (ts, sib["id"]),
                    )
                    retained.append(sib["id"])
            row = db.execute("SELECT * FROM materials WHERE id=?", (material_id,)).fetchone()
            return {"adopted": self._material(row), "retained_material_ids": retained}

    def add_supplement(self, material_id: str, author: str, text: str) -> dict[str, Any]:
        ts = now_text()
        sid = f"SUP-{uuid.uuid4().hex[:10]}"
        with closing(self.connect()) as db, db:
            row = db.execute("SELECT id FROM materials WHERE id=?", (material_id,)).fetchone()
            if not row:
                raise KeyError(material_id)
            db.execute(
                "INSERT INTO supplements(id,material_id,author,text,review_id,created_at) VALUES(?,?,?,?,?,?)",
                (sid, material_id, author or "值班员", text, None, ts),
            )
            db.execute(
                "UPDATE materials SET status='已补校', updated_at=? WHERE id=?", (ts, material_id)
            )
            material = self._material(
                db.execute("SELECT * FROM materials WHERE id=?", (material_id,)).fetchone(),
                [dict(r) for r in db.execute(
                    "SELECT * FROM supplements WHERE material_id=? ORDER BY id", (material_id,)
                ).fetchall()],
            )
        return material

    # ---------------------------------------------------------- idempotency
    def save_intake_op(self, key: str, payload: dict[str, Any]) -> None:
        with closing(self.connect()) as db, db:
            db.execute(
                "INSERT OR IGNORE INTO intake_ops(idempotency_key,case_id,material_id,review_id,"
                "response_json,created_at) VALUES(?,?,?,?,?,?)",
                (
                    key, payload.get("case_id"), payload.get("material_id"),
                    payload.get("review_id"), json.dumps(payload, ensure_ascii=False), now_text(),
                ),
            )

    def get_intake_op(self, key: str) -> dict[str, Any] | None:
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT * FROM intake_ops WHERE idempotency_key=?", (key,)
            ).fetchone()
            if not row:
                return None
            data = dict(row)
            try:
                data["response"] = json.loads(row["response_json"])
            except json.JSONDecodeError:
                data["response"] = None
            return data


excerpt_store = ExcerptStore()
