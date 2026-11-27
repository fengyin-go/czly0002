"""套保计划领域服务：根据运输在途和价格风险制定期货套期保值计划，连接运输追踪和行情。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, CrossModuleRule
from app.store import store


class HedgingPlanService(BaseModuleService):
    MODULE = "hedging_plan"
    ENTITY = "套保计划"
    MODULE_LABEL = "套保计划"
    LIST_FIELDS = ["品种名称", "套保方向", "套保数量", "合约月份",
                   "标的合约", "套保比例", "建仓均价", "盈亏状态",
                   "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["品种名称", "套保方向", "套保数量", "合约月份"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认套保": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    CROSS_MODULE_RULES = [
        CrossModuleRule(
            source_module="transport_tracking", match_field="登记批号", source_field="登记批号",
            required_status="已确认",
            failure_message="运输追踪记录尚未确认，当前不能制定套保计划",
        ),
    ]
    CONSUMERS = [
        BusinessConsumer(module="price_quotation", artifact="套保头寸数量",
                        consumer_action="更新市场风险评估", status_requirement="已确认"),
    ]

    HEDGE_DIRECTIONS = ["买入套保", "卖出套保"]
    CONTRACT_MONTHS = [
        "2026-01", "2026-02", "2026-03", "2026-04", "2026-05", "2026-06",
        "2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12",
    ]
    INSTRUMENTS = {
        "铜": "CU", "锌": "ZN", "铅": "PB", "镍": "NI", "锡": "SN", "铝": "AL",
    }

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "确认套保":
            direction = entry.get("套保方向", "")
            if direction and direction not in self.HEDGE_DIRECTIONS:
                return f"套保方向「{direction}」不在可用方向列表中"
            contract_month = entry.get("合约月份", "")
            if contract_month and contract_month not in self.CONTRACT_MONTHS:
                return f"合约月份「{contract_month}」不在可用月份列表中"
            try:
                quantity = int(entry.get("套保数量", 0))
            except (ValueError, TypeError):
                return "套保数量不是有效整数"
            if quantity <= 0:
                return "套保数量必须为正数"
            ratio = float(entry.get("套保比例", 0) or 0)
            if not 0 < ratio <= 1:
                return "套保比例应在 0-1 之间"
        return None

    def active_hedges(self) -> list[dict[str, Any]]:
        return [r for r in store.rows(self.MODULE) if r.get("status") == "已确认"]

    def hedge_exposure(self) -> dict[str, Any]:
        rows = store.rows(self.MODULE)
        by_commodity = {}
        for row in rows:
            if row.get("status") != "已确认":
                continue
            comm = row.get("品种名称", "其他")
            by_commodity.setdefault(comm, {"long": 0, "short": 0})
            qty = int(row.get("套保数量", 0))
            if "买" in row.get("套保方向", ""):
                by_commodity[comm]["long"] += qty
            else:
                by_commodity[comm]["short"] += qty
        return {"total_positions": sum(1 for r in rows if r.get("status") == "已确认"),
                "by_commodity": by_commodity}