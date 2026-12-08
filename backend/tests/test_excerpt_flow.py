"""摘录复制与人工研判收稿流转测试（dfzr20029 补充场景）。

覆盖：摘录清单种子、复制回执按编号隔离、纯文本提交落库与唯一引用、
幂等恢复、继续收稿的新旧版本编排、补校留存，以及复制同步不触碰预测/标签。
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.scenario_fixtures import DUP_TEXT, JIA_YI_CASE_ID, MARKER_TEXT, YI_CORRECTION_TEXT

client = TestClient(app)


class TestExcerptBoardSeed:
    def test_board_contains_jia_yi_case_and_marker(self):
        board = client.get("/api/excerpts").json()
        refs = {m["source_ref"] for m in board["materials"]}
        assert {"feedback:3", "feedback:6", "feedback:7"} <= refs
        case = next(c for c in board["cases"] if c["case_id"] == JIA_YI_CASE_ID)
        kinds = {m["version_kind"] for m in case["materials"]}
        assert kinds == {"signed", "correction"}
        marker = next(m for m in board["materials"] if m["source_ref"] == "feedback:3")
        assert marker["text"] == MARKER_TEXT
        assert "\n" in marker["text"]


class TestCopySyncNumbering:
    def test_identical_text_two_refs_stay_separate(self):
        """相同预测文字的两笔记录同步后必须指向各自编号，不得合并串单。"""
        payload_a = {
            "source_ref": "test:dup-a", "source_label": "测试记录 #DUP-A",
            "text": DUP_TEXT, "request_token": "tok-dup-a",
            "source_surface": "test",
        }
        payload_b = {
            "source_ref": "test:dup-b", "source_label": "测试记录 #DUP-B",
            "text": DUP_TEXT, "request_token": "tok-dup-b",
            "source_surface": "test",
        }
        ra = client.post("/api/excerpts/copy-sync", json=payload_a)
        rb = client.post("/api/excerpts/copy-sync", json=payload_b)
        assert ra.status_code == 200 and rb.status_code == 200
        ma, mb = ra.json()["material"], rb.json()["material"]
        assert ma["id"] != mb["id"]
        assert ma["source_ref"] == "test:dup-a" and mb["source_ref"] == "test:dup-b"
        assert ma["text"] == mb["text"] == DUP_TEXT
        board = client.get("/api/excerpts").json()
        tokens = {r["request_token"] for r in board["receipts"]}
        assert {"tok-dup-a", "tok-dup-b"} <= tokens

    def test_copy_sync_does_not_touch_feedback_labels(self):
        before = client.get("/api/feedback?size=200").json()["total"]
        triage_before = len(client.get("/api/triage/recent").json()["items"])
        resp = client.post(
            "/api/excerpts/copy-sync",
            json={"source_ref": "test:no-mutation", "text": "复制动作只读原文", "outcome": "success"},
        )
        assert resp.status_code == 200
        after = client.get("/api/feedback?size=200").json()["total"]
        triage_after = len(client.get("/api/triage/recent").json()["items"])
        assert before == after
        assert triage_before == triage_after


class TestIntakeCitation:
    def test_plain_text_intake_persists_verbatim_with_one_citation(self):
        key = "test-intake-key-001"
        resp = client.post(
            "/api/excerpts/intake",
            json={
                "text": "纯文本受理段落第一行\n第二行保留换行 <b>字面标记</b>",
                "reviewer": "测试值班员",
                "label": "测试标签",
                "idempotency_key": key,
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["ok"] is True
        review_id = data["review"]["id"]
        assert data["review"]["status"] == "已确认"
        assert data["review"]["研判意见"] == "纯文本受理段落第一行\n第二行保留换行 <b>字面标记</b>"
        assert data["review"]["引用摘录编号"] == data["material"]["id"]

        # 落库的研判记录可经通用资源接口读回，文字逐字一致。
        got = client.get(f"/api/review/{review_id}").json()
        assert got["研判意见"] == data["review"]["研判意见"]
        assert got["引用摘录编号"] == data["review"]["引用摘录编号"]

        # 同一幂等键重放只恢复原记录，不产生第二条研判。
        replay = client.post(
            "/api/excerpts/intake",
            json={"text": "纯文本受理段落第一行\n第二行保留换行 <b>字面标记</b>", "idempotency_key": key},
        ).json()
        assert replay["recovered"] is True
        assert replay["review"]["id"] == review_id
        lookup = client.get(f"/api/excerpts/intake/{key}")
        assert lookup.status_code == 200
        assert lookup.json()["operation"]["review_id"] == review_id

    def test_continue_case_prefers_new_correction_and_retains_old_signature(self):
        case_id = "TEST-CASE-CONTINUE"
        client.post("/api/excerpts/copy-sync", json={
            "source_ref": "test:case-signed", "source_label": "测试案·甲已签",
            "text": "甲的旧签段\n旧结论", "case_id": case_id, "author": "甲",
            "version_kind": "signed", "version_no": 1,
        })
        client.post("/api/excerpts/copy-sync", json={
            "source_ref": "test:case-correction", "source_label": "测试案·乙更正",
            "text": YI_CORRECTION_TEXT, "case_id": case_id, "author": "乙",
            "version_kind": "correction", "version_no": 2,
        })
        resp = client.post(
            f"/api/excerpts/cases/{case_id}/continue",
            json={"operator": "签回人", "idempotency_key": "test-continue-key"},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["decision"] == "new-version-takeover"
        assert data["review"]["研判意见"] == YI_CORRECTION_TEXT
        adopted_id = data["adopted_material"]["id"]
        assert data["review"]["引用摘录编号"] == adopted_id
        retained = [m["id"] for m in data["retained_materials"]]
        assert len(retained) == 1 and retained[0] != adopted_id

        board = client.get("/api/excerpts").json()
        case = next(c for c in board["cases"] if c["case_id"] == case_id)
        statuses = {m["id"]: m["status"] for m in case["materials"]}
        assert statuses[adopted_id] == "已正式引用"
        assert all(s != "已正式引用" for mid, s in statuses.items() if mid != adopted_id)

        # 再次从另一入口继续：直接恢复已有引用，不重复签段落。
        again = client.post(f"/api/excerpts/cases/{case_id}/continue", json={"operator": "签回人"}).json()
        assert again["recovered"] is True
        assert again["review"]["id"] == data["review"]["id"]

        # 未采用的旧签段仍可补校，内容追加留存。
        old_id = retained[0]
        sup = client.post(
            f"/api/excerpts/materials/{old_id}/supplement",
            json={"author": "甲", "text": "甲补校：旧签事实属实，以新版更正为准。"},
        )
        assert sup.status_code == 200
        material = sup.json()["material"]
        assert any("甲补校" in s["text"] for s in material["supplements"])


class TestClipboardContract:
    def test_denied_receipt_can_be_synced_without_success_claim(self):
        resp = client.post("/api/excerpts/copy-sync", json={
            "source_ref": "test:denied", "source_label": "测试记录 #DENIED",
            "text": MARKER_TEXT, "outcome": "denied", "channel": "clipboard-api",
            "request_token": "tok-denied",
        })
        assert resp.status_code == 200
        receipts = client.get("/api/excerpts/receipts").json()["items"]
        denied = next(r for r in receipts if r["request_token"] == "tok-denied")
        assert denied["outcome"] == "denied"
        assert denied["source_label"] == "测试记录 #DENIED"
