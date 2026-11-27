"""招标看板领域服务：采购招标发布与中标管理，中标后创建批次接收，连接供应链源头。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, PostActionResult
from app.store import store


class TenderBoardService(BaseModuleService):
    MODULE = "tender_board"
    ENTITY = "招标"
    MODULE_LABEL = "招标看板"
    LIST_FIELDS = ["招标编号", "品种需求", "数量区间", "截标时刻",
                   "矿源要求", "品质指标", "交货方式", "评标方式",
                   "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["招标编号", "品种需求", "数量区间", "截标时刻"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"发布招标": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    POST_ACTIONS = {
        "确认结果": [
            PostActionResult(target_module="batch_receipt", target_field="登记批号",
                            target_status="草稿",
                            side_effect="中标确认后通知批次接收岗创建批次接收单"),
        ],
    }
    CONSUMERS = [
        BusinessConsumer(module="batch_receipt", artifact="中标确认的招标编号",
                        consumer_action="创建到港批次接收单", status_requirement="已确认"),
    ]

    DELIVERY_METHODS = ["CIF", "FOB", "CFR", "DES"]
    EVAL_METHODS = ["最低价中标", "综合评分法", "性价比法", "资格后审"]

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "发布招标":
            qty = entry.get("数量区间", 0)
            try:
                qty_val = int(qty)
            except (ValueError, TypeError):
                return f"数量区间「{qty}」不是有效整数"
            if qty_val <= 0:
                return "数量区间必须为正整数"
        return None

    def active_tenders(self) -> list[dict[str, Any]]:
        return [r for r in store.rows(self.MODULE) if r.get("status") == "已确认"]

    def tender_by_commodity(self, commodity: str) -> list[dict[str, Any]]:
        return [r for r in store.rows(self.MODULE)
                if commodity in str(r.get("品种需求", ""))]

    def tender_summary(self) -> dict[str, Any]:
        rows = store.rows(self.MODULE)
        return {"total_tenders": len(rows),
                "active": sum(1 for r in rows if r.get("status") == "已确认"),
                "by_commodity": {r.get("品种需求", "其他"): 0 for r in rows}}