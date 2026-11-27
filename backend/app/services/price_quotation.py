"""计价行情领域服务：录入和确认有色金属现货报价，价格影响结算计算中的计价系数。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, PostActionResult
from app.store import store


class PriceQuotationService(BaseModuleService):
    MODULE = "price_quotation"
    ENTITY = "行情报价"
    MODULE_LABEL = "计价行情"
    LIST_FIELDS = ["品种名称", "报价日期", "现货价格", "价格来源",
                   "涨跌幅", "升贴水", "计价货币", "价格单位",
                   "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["品种名称", "报价日期", "现货价格", "价格来源"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认行情": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    POST_ACTIONS = {
        "确认行情": [
            PostActionResult(target_module="settle_calc", target_field="合同编号",
                            target_status=None,
                            side_effect="行情确认后结算计算可引用最新现货价格"),
        ],
    }
    CONSUMERS = [
        BusinessConsumer(module="settle_calc", artifact="最新现货价格",
                        consumer_action="更新计价系数与结算金额", status_requirement="已确认"),
    ]

    COMMODITIES = [
        "铜精矿", "锌精矿", "铅精矿", "镍矿", "锡精矿",
        "铝土矿", "锑精矿", "钨精矿", "钼精矿", "铬矿",
    ]
    PRICE_SOURCES = ["LME", "SHFE", "MB", "普氏", "Fastmarkets", "亚洲金属网"]

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "确认行情":
            try:
                price = float(entry.get("现货价格", 0))
            except (ValueError, TypeError):
                return f"现货价格「{entry.get('现货价格')}」不是有效数字"
            if price <= 0:
                return "现货价格必须为正数"
            commodity = entry.get("品种名称", "")
            if commodity and commodity not in self.COMMODITIES:
                return f"品种「{commodity}」不在可报价品种列表中"
        return None

    def latest_price(self, commodity: str) -> float | None:
        rows = [r for r in store.find_all_by_field(self.MODULE, "品种名称", commodity)
                if r.get("status") == "已确认"]
        if rows:
            return max(float(r.get("现货价格", 0)) for r in rows)
        return None

    def price_trend(self, commodity: str) -> dict[str, Any]:
        rows = [r for r in store.find_all_by_field(self.MODULE, "品种名称", commodity)
                if r.get("status") == "已确认"]
        prices = [float(r.get("现货价格", 0)) for r in rows]
        return {"commodity": commodity, "latest": prices[-1] if prices else None,
                "avg_7d": round(sum(prices[-7:]) / min(len(prices[-7:]), 1), 2) if prices else None,
                "records": len(prices)}