"""交易对手领域服务：管理交易对手信用等级与授信额度，连接发票审核与风控决策。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, PostActionResult
from app.store import store


class CounterpartyInfoService(BaseModuleService):
    MODULE = "counterparty_info"
    ENTITY = "交易对手"
    MODULE_LABEL = "交易对手"
    LIST_FIELDS = ["对手名称", "信用等级", "授信额度", "合作年限",
                   "营业执照号", "注册所在地", "已用额度", "逾期记录",
                   "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["对手名称", "信用等级", "授信额度", "合作年限"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认对手": "已确认", "降低信用": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["降低信用"]

    POST_ACTIONS = {
        "确认对手": [
            PostActionResult(target_module="contract_term", target_field="品种规格",
                            target_status=None,
                            side_effect="交易对手确认后更新合同联动信息"),
        ],
    }
    CONSUMERS = [
        BusinessConsumer(module="contract_term", artifact="交易对手信用等级",
                        consumer_action="校验签约资格", status_requirement="已确认"),
        BusinessConsumer(module="invoice_audit", artifact="授信额度",
                        consumer_action="控制开票金额上限", status_requirement="已确认"),
    ]

    CREDIT_LEVELS = ["AAA级", "AA级", "A级", "BBB级", "BB级", "B级", "D级"]

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "确认对手":
            credit = entry.get("信用等级", "")
            if credit and credit not in self.CREDIT_LEVELS:
                return f"信用等级「{credit}」不在标准等级列表中"
            try:
                limit = float(entry.get("授信额度", 0) or 0)
            except (ValueError, TypeError):
                return "授信额度不是有效数字"
            if limit <= 0 and entry.get("信用等级") != "D级":
                return "授信额度必须为正数"
        return None

    def check_credit(self, counterparty: str) -> dict[str, Any]:
        """校验交易对手信用等级和授信额度。"""
        cp = store.find_by_field(self.MODULE, "对手名称", counterparty)
        if not cp:
            return {"ok": False, "reason": f"交易对手「{counterparty}」不存在"}
        credit = cp.get("信用等级", "未评级")
        limit = float(cp.get("授信额度", 0) or 0)
        used = float(cp.get("已用额度", 0) or 0)
        available = limit - used
        return {"ok": credit not in ("D级",) and available > 0,
                "credit_level": credit, "credit_limit": limit,
                "used_amount": used, "available": available,
                "years": cp.get("合作年限", 0)}

    def counterparty_portfolio(self) -> dict[str, Any]:
        rows = store.rows(self.MODULE)
        by_credit = {}
        for row in rows:
            level = row.get("信用等级", "未评级")
            by_credit.setdefault(level, [])
            by_credit[level].append(row.get("对手名称"))
        return {"total": len(rows), "by_credit_level": {k: len(v) for k, v in by_credit.items()}}