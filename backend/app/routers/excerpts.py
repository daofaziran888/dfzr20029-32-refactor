"""摘录接收端接口：复制回执同步、纯文本收稿、继续收稿编排与补校。

路由在通用资源路由之前注册，保证 ``/api/excerpts`` 等固定路径不被
``/api/{module}`` 动态路由吞掉。业务编排集中在本路由调用的
``ExcerptStore`` 与 ``ReviewService``，路由层不直接写状态规则。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.excerpt_store import excerpt_store
from app.services import service_for

router = APIRouter(prefix="/api", tags=["摘录收稿"])


class CopySyncPayload(BaseModel):
    source_ref: str = Field(min_length=1)
    text: str = Field(min_length=1)
    source_label: str | None = None
    source_surface: str | None = "feedback"
    source_module: str | None = None
    inbox_ref: str | None = None
    author: str | None = None
    version_kind: str | None = "original"
    version_label: str | None = None
    case_id: str | None = None
    title: str | None = None
    receipt_id: str | None = None
    request_token: str | None = None
    outcome: str | None = "success"
    channel: str | None = "clipboard-api"
    detail: str | None = None


class IntakePayload(BaseModel):
    material_id: str | None = None
    # 纯文本受理框里的真实文字；提交时以它（或 opinion）作为研判意见。
    text: str | None = None
    opinion: str | None = None
    reviewer: str | None = "值班员"
    label: str | None = "待复核"
    inbox_ref: str | None = None
    case_id: str | None = None
    escalate: str | None = "待定"
    idempotency_key: str | None = None
    request_token: str | None = None


class ContinuePayload(BaseModel):
    operator: str | None = "签回人"
    idempotency_key: str | None = None


class SupplementPayload(BaseModel):
    text: str = Field(min_length=1)
    author: str | None = "值班员"


def _review_service():
    service = service_for("review")
    if service is None:  # pragma: no cover - 注册表始终包含 review
        raise HTTPException(status_code=500, detail="人工研判服务未注册")
    return service


def _submit_intake(
    *,
    material: dict[str, Any],
    adopted_text: str,
    reviewer: str,
    label: str,
    inbox_ref: str | None,
    case_id: str | None,
    idempotency_key: str | None,
) -> tuple[dict[str, Any], bool]:
    """唯一正式引用落库；同一幂等键重复提交只返回首次结果（恢复回执）。"""
    if idempotency_key:
        previous = excerpt_store.get_intake_op(idempotency_key)
        if previous is not None and previous.get("response"):
            # 极端情况下首次提交已落库但引用标记未写完，这里补写并返回原回执。
            if previous.get("review_id") and previous.get("material_id"):
                excerpt_store.mark_citation(
                    previous["material_id"],
                    int(previous["review_id"]),
                    f"研判记录 #{previous['review_id']}",
                    previous.get("case_id"),
                )
            response = dict(previous["response"])
            response["recovered"] = True
            return response, True

    review = _review_service().create_intake_review(
        opinion_text=adopted_text,
        inbox_ref=inbox_ref or material.get("inbox_ref") or "INBOX-UNKNOWN",
        reviewer=reviewer or "值班员",
        label=label or "待复核",
        case_id=case_id or material.get("case_id"),
        material_id=material["id"],
        source_label=material.get("source_label"),
        idempotency_key=idempotency_key,
    )
    citation = excerpt_store.mark_citation(
        material["id"],
        review["id"],
        f"研判记录 #{review['id']}",
        case_id=case_id or material.get("case_id"),
    )
    response = {
        "ok": True,
        "message": (
            f"研判记录 #{review['id']} 已提交收稿，正式引用 {material['id']}"
            f"（{material.get('source_label') or material['id']}）；"
            f"同案 {len(citation['retained_material_ids'])} 段材料留存为独立证据。"
        ),
        "review": review,
        "material": excerpt_store.get_material(material["id"]),
        "retained_material_ids": citation["retained_material_ids"],
        "idempotency_key": idempotency_key,
        "recovered": False,
    }
    if idempotency_key:
        excerpt_store.save_intake_op(
            idempotency_key,
            {
                **response,
                "case_id": case_id or material.get("case_id"),
                "material_id": material["id"],
                "review_id": review["id"],
            },
        )
    return response, False


@router.get("/excerpts")
def excerpt_board() -> dict[str, Any]:
    """摘录清单总览：材料、同案编排、复制回执。"""
    return excerpt_store.board()


@router.get("/excerpts/materials")
def list_materials(case_id: str | None = None) -> dict[str, Any]:
    return {"items": excerpt_store.list_materials(case_id=case_id)}


@router.get("/excerpts/cases")
def list_cases() -> dict[str, Any]:
    return {"items": excerpt_store.list_cases()}


@router.get("/excerpts/receipts")
def list_receipts(limit: int = 50) -> dict[str, Any]:
    return {"items": excerpt_store.list_receipts(limit=limit)}


@router.get("/excerpts/intake/{idempotency_key}")
def get_intake_receipt(idempotency_key: str) -> dict[str, Any]:
    op = excerpt_store.get_intake_op(idempotency_key)
    if op is None:
        raise HTTPException(status_code=404, detail="没有找到该收稿幂等键对应的提交回执")
    return {"ok": True, "operation": op}


@router.post("/excerpts/copy-sync")
def sync_copy(payload: CopySyncPayload) -> dict[str, Any]:
    """把一笔复制结果同步进摘录清单；回执必须带源记录编号。"""
    try:
        material, receipt = excerpt_store.sync_copy(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"ok": True, "material": material, "receipt": receipt}


# 兼容更短的动作路径。
@router.post("/excerpts/copy")
def sync_copy_alias(payload: CopySyncPayload) -> dict[str, Any]:
    return sync_copy(payload)


@router.post("/excerpts/intake")
def submit_intake(payload: IntakePayload) -> dict[str, Any]:
    """纯文本受理入口的正式提交：只有这里（与继续收稿）才落研判记录。"""
    if payload.material_id:
        material = excerpt_store.get_material(payload.material_id)
        if material is None:
            raise HTTPException(status_code=404, detail=f"摘录材料 {payload.material_id} 不存在")
    else:
        text = (payload.opinion or payload.text or "").strip()
        if not text:
            raise HTTPException(status_code=422, detail="受理内容为空：请先载入摘录或粘贴纯文本")
        material = excerpt_store.register_material(
            text=text,
            source_label="纯文本入口受理（未关联摘录编号）",
            source_surface="review-plain",
            source_module="review",
            author=payload.reviewer or "值班员",
            case_id=payload.case_id,
            inbox_ref=payload.inbox_ref,
            title="纯文本受理段落",
        )

    adopted_text = payload.opinion or payload.text or material["text"]
    if not adopted_text or not adopted_text.strip():
        raise HTTPException(status_code=422, detail="研判意见为空，无法提交研判记录")

    response, _recovered = _submit_intake(
        material=material,
        adopted_text=adopted_text,
        reviewer=payload.reviewer or "值班员",
        label=payload.label or "待复核",
        inbox_ref=payload.inbox_ref,
        case_id=payload.case_id or material.get("case_id"),
        idempotency_key=payload.idempotency_key or payload.request_token,
    )
    return response


@router.post("/excerpts/cases/{case_id}/continue")
def continue_case(case_id: str, payload: ContinuePayload) -> dict[str, Any]:
    """签回人只按“继续收稿”；系统在沿用旧签与新版接手之间编排。"""
    cases = {case["case_id"]: case for case in excerpt_store.list_cases()}
    case = cases.get(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"研判事项 {case_id} 不在摘录清单中")
    materials = case["materials"]

    # 恢复路径：该事项已有正式引用（可能提交落库但回执丢失），直接取回。
    cited = [m for m in materials if m.get("formal_review_id")]
    if cited:
        adopted = cited[0]
        review = _review_service().get_entry(int(adopted["formal_review_id"]))
        return {
            "ok": True,
            "recovered": True,
            "decision": "already-accepted",
            "arrangement": "该事项已有正式引用，直接恢复首次收稿结果，不重复签段落。",
            "message": f"已恢复研判记录 #{adopted['formal_review_id']} 的收稿回执",
            "review": review,
            "adopted_material": adopted,
            "retained_materials": [m for m in materials if m["id"] != adopted["id"]],
            "supplementable": [
                {"id": m["id"], "source_label": m["source_label"], "author": m.get("author")}
                for m in materials if m["id"] != adopted["id"]
            ],
        }

    corrections = [m for m in materials if m.get("version_kind") == "correction"]
    signed = [m for m in materials if m.get("version_kind") == "signed"]
    if corrections:
        adopted = max(corrections, key=lambda m: (m.get("version_no", 1), m.get("created_at", "")))
        decision = "new-version-takeover"
        arrangement = (
            "检测到更正段为更新版本：系统安排新版（乙的更正段）接手续办，"
            "甲的已签段仍作为独立证据留存，可继续补校。"
        )
    elif signed:
        adopted = max(signed, key=lambda m: (m.get("version_no", 1), m.get("created_at", "")))
        decision = "reuse-old-signature"
        arrangement = "没有更新的更正版本：系统沿用旧签（甲的已签段）作为唯一正式引用。"
    else:
        adopted = max(materials, key=lambda m: (m.get("version_no", 1), m.get("created_at", "")))
        decision = "adopt-latest"
        arrangement = "系统采用该事项下最新的一段材料作为唯一正式引用。"

    key = payload.idempotency_key or f"continue-{case_id}-{adopted['id']}"
    response, _ = _submit_intake(
        material=adopted,
        adopted_text=adopted["text"],
        reviewer=payload.operator or "签回值班员",
        label="待复核",
        inbox_ref=case.get("inbox_ref") or adopted.get("inbox_ref"),
        case_id=case_id,
        idempotency_key=key,
    )
    response.update(
        {
            "decision": decision,
            "arrangement": arrangement,
            "adopted_material": response.get("material"),
            "retained_materials": [
                excerpt_store.get_material(mid)
                for mid in response.get("retained_material_ids", [])
            ],
            "supplementable": [
                {"id": m["id"], "source_label": m["source_label"], "author": m.get("author")}
                for m in materials if m["id"] != adopted["id"]
            ],
        }
    )
    return response


@router.post("/excerpts/materials/{material_id}/supplement")
def supplement_material(material_id: str, payload: SupplementPayload) -> dict[str, Any]:
    """未被正式引用的材料仍可由原作者/值班员补校，补校内容追加保留。"""
    try:
        material = excerpt_store.add_supplement(
            material_id, payload.author or "值班员", payload.text.strip()
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"摘录材料 {material_id} 不存在") from exc
    return {"ok": True, "message": f"已为 {material['source_label']} 追加补校", "material": material}
