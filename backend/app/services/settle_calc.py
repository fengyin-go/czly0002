"""结算计算领域服务：品位×计价系数×结算干吨=结算金额，连接品位判定、合同条款和计价行情。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, CrossModuleRule, PostActionResult
from app.store import store
from app.services.business import BusinessOrchestrator


class SettleCalcService(BaseModuleService):
    MODULE = "settle_calc"
    ENTITY = "结算单"
    MODULE_LABEL = "结算计算"
    LIST_FIELDS = ["合同编号", "结算干吨", "计价系数", "结算金额",
                   "品位等级", "现货价格", "结算方式字", "结算币种",
                   "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["合同编号", "结算干吨", "计价系数"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认结算": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    CROSS_MODULE_RULES = [
        CrossModuleRule(
            source_module="contract_term", match_field="合同编号", source_field="合同编号",
            required_status="已确认",
            failure_message="合同 {value} 尚未确认，需先确认合同条款",
        ),
        CrossModuleRule(
            source_module="grade_judgment", match_field="合同编号", source_field="批次编号",
            required_status="已确认",
            failure_message="品位判定尚未确认，需先完成品位判定",
        ),
    ]
    POST_ACTIONS = {
        "确认结算": [
            PostActionResult(target_module="invoice_audit", target_field="结算编号",
                            target_status="草稿",
                            side_effect="结算确认后通知开票岗生成发票并提交审核"),
        ],
    }
    CONSUMERS = [
        BusinessConsumer(module="invoice_audit", artifact="已确认的结算金额",
                        consumer_action="生成发票并审核金额", status_requirement="已确认"),
    ]

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "确认结算":
            try:
                dry_ton = float(entry.get("结算干吨", 0))
                coefficient = float(entry.get("计价系数", 0))
                amount = float(entry.get("结算金额", 0))
            except (ValueError, TypeError):
                return "结算参数包含无效数字"
            if dry_ton <= 0:
                return "结算干吨必须为正数"
            if coefficient <= 0 or coefficient > 1:
                return "计价系数应在 0-1 之间"
            if amount <= 0:
                return "结算金额必须为正数"
            # 校验计算一致性
            spot_price = float(entry.get("现货价格", 0))
            expected = round(dry_ton * coefficient * spot_price, 2)
            tolerance = max(expected * 0.01, 10)
            if abs(amount - expected) > tolerance and spot_price > 0:
                return f"结算金额 {amount} 与公式结果 {expected} 偏差过大"
        return None

    def auto_calculate(self, contract_id: str, grade_level: str,
                       spot_price: float, dry_ton: float,
                       price_coefficient: float | None = None) -> dict[str, Any]:
        """自动执行结算计算。"""
        return BusinessOrchestrator.calculate_settle_amount(
            grade_level, spot_price, dry_ton, price_coefficient)

    def pending_settlements(self) -> list[dict[str, Any]]:
        return [r for r in store.rows(self.MODULE) if r.get("pending")]

    def settlement_summary(self) -> dict[str, Any]:
        rows = store.rows(self.MODULE)
        confirmed = [float(r.get("结算金额", 0)) for r in rows if r.get("status") == "已确认"]
        return {"total_settlements": len(rows),
                "total_amount": round(sum(confirmed), 2),
                "avg_amount": round(sum(confirmed) / len(confirmed), 2) if confirmed else 0}