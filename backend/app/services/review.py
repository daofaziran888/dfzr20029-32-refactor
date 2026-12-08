"""人工研判领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。

除通用登记/动作外，这里提供“摘录收稿”专用落库：
纯文本受理入口实际提交时创建一条正式研判记录（状态直达“已确认”），
并在记录上写明唯一正式引用的摘录编号；复制、粘贴本身不会走到这里。
"""
from __future__ import annotations

from datetime import date
from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class ReviewService(BaseModuleService):
    MODULE = "review"
    ENTITY = "研判记录"
    OPERATION_TERM = "提交确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["舆情编号", "研判人", "研判意见", "研判标签", "研判日期", "是否升级", "处理结果"]
    REQUIRED_FIELDS = ["舆情编号", "研判人", "研判意见"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "提交研判记录": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def create_intake_review(
        self,
        *,
        opinion_text: str,
        inbox_ref: str,
        reviewer: str,
        label: str,
        case_id: str | None,
        material_id: str | None,
        source_label: str | None,
        idempotency_key: str | None,
        escalate: str = "待定",
        result_note: str = "已通过纯文本摘录入口收稿",
    ) -> dict[str, Any]:
        """创建并正式提交一条研判记录。

        与通用登记不同：这条记录由“提交研判记录”动作直接落为已确认，
        研判意见保存受理到的真实段落原文（保留换行），并只挂一个正式引用。
        """
        opinion_text = opinion_text.strip("\n")
        with store.edit(self.MODULE):
            rows = store.rows(self.MODULE)
            entry = {
                "id": max((int(row.get("id", 0)) for row in rows), default=0) + 1,
                "舆情编号": inbox_ref or "INBOX-UNKNOWN",
                "研判人": reviewer or "值班员",
                "研判意见": opinion_text,
                "研判标签": label or "待复核",
                "研判日期": date.today().isoformat(),
                "是否升级": escalate or "待定",
                "处理结果": result_note,
                "status": "已确认",
                "pending": False,
                "abnormal": False,
                "收稿入口": "纯文本摘录受理",
                "case_id": case_id or "",
                "引用摘录编号": material_id or "",
                "引用来源编号": source_label or "",
                "幂等键": idempotency_key or "",
            }
            rows.append(entry)
            return dict(entry)
