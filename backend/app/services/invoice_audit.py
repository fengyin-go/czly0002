"""发票审核领域服务：结算确认后开票并校验金额与合同一致性，连接结算计算与交易对手。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, CrossModuleRule, PostActionResult
from app.store import store


class InvoiceAuditService(BaseModuleService):
    MODULE = "invoice_audit"
    ENTITY = "发票"
    MODULE_LABEL = "发票审核"
    LIST_FIELDS = ["结算编号", "发票金额", "税额", "开票日期",
                   "发票号码", "税率", "校验状态", "比对结果",
                   "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["结算编号", "发票金额", "税额", "开票日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认开票": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    CROSS_MODULE_RULES = [
        CrossModuleRule(
            source_module="settle_calc", match_field="结算编号", source_field="合同编号",
            required_status="已确认",
            failure_message="结算单尚未确认，不能审核发票",
        ),
    ]
    POST_ACTIONS = {
        "确认开票": [
            PostActionResult(target_module="counterparty_info", target_field="对手名称",
                            target_status=None,
                            side_effect="发票审核通过后更新交易对手的信用额度和合作记录"),
        ],
    }
    CONSUMERS = [
        BusinessConsumer(module="counterparty_info", artifact="已审核的发票金额",
                        consumer_action="更新授信额度和合作记录", status_requirement="已确认"),
    ]

    TAX_RATES = [0.00, 0.06, 0.09, 0.13]

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "确认开票":
            try:
                amount = float(entry.get("发票金额", 0))
                tax = float(entry.get("税额", 0))
                rate = float(entry.get("税率", 0))
            except (ValueError, TypeError):
                return "发票参数包含无效数字"
            if amount <= 0:
                return "发票金额必须为正数"
            if tax < 0:
                return "税额不能为负"
            if rate not in self.TAX_RATES:
                return f"税率 {rate} 不在允许税率列表 {self.TAX_RATES} 中"
            # 校验结算金额与发票金额是否匹配
            settle = store.find_by_field("settle_calc", "合同编号", entry.get("结算编号", ""))
            if settle:
                settle_amount = float(settle.get("结算金额", 0))
                if abs(amount - settle_amount) > max(settle_amount * 0.01, 10):
                    return f"发票金额 {amount} 与结算金额 {settle_amount} 偏差过大"
        return None

    def invoices_by_settle(self, settle_id: str) -> list[dict[str, Any]]:
        return store.find_all_by_field(self.MODULE, "结算编号", settle_id)

    def invoice_summary(self) -> dict[str, Any]:
        rows = store.rows(self.MODULE)
        confirmed = [float(r.get("发票金额", 0)) for r in rows if r.get("status") == "已确认"]
        return {"total_invoices": len(rows),
                "total_amount": round(sum(confirmed), 2),
                "pending_review": sum(1 for r in rows if r.get("pending"))}