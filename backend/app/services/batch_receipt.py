"""批次接收领域服务：矿产品到港接收登记，是质检链的入口模块。

该模块依赖招标看板的中标结果（tender_board→batch_receipt），
确认后的批次可触发取样分样流程（→sample_divide）。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, CrossModuleRule, PostActionResult
from app.store import store


class BatchReceiptService(BaseModuleService):
    MODULE = "batch_receipt"
    ENTITY = "批次单"
    MODULE_LABEL = "批次接收"
    LIST_FIELDS = ["矿产品种", "矿源地", "毛重吨数", "装港", "卸港",
                   "接收人员", "责任岗位", "登记批号", "合同关联", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["矿产品种", "矿源地", "毛重吨数", "接收人员"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认接收": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    CROSS_MODULE_RULES = [
        CrossModuleRule(
            source_module="tender_board",
            match_field="合同关联",
            source_field="招标编号",
            required_status="已确认",
            failure_message="关联招标记录{value}未确认中标，不能接收批次",
        ),
    ]

    POST_ACTIONS = {
        "确认接收": [
            PostActionResult(
                target_module="sample_divide",
                target_field="批次编号",
                target_status="待确认",
                side_effect="批次确认后通知取样分样岗创建分样单",
            ),
        ],
        "标记异常": [
            PostActionResult(
                target_module="sample_divide",
                target_field="批次编号",
                target_status=None,
                side_effect="批次异常标记，暂停关联的取样分样流程",
            ),
        ],
    }

    CONSUMERS = [
        BusinessConsumer(module="sample_divide", artifact="已确认的批次信息",
                        consumer_action="创建分样单", status_requirement="已确认"),
    ]

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "确认接收":
            gross_weight_str = entry.get("毛重吨数", "0")
            try:
                gross_weight = float(gross_weight_str)
            except (ValueError, TypeError):
                return f"毛重吨数「{gross_weight_str}」不是有效数值"
            if gross_weight <= 0:
                return "毛重吨数必须大于零"
            if gross_weight > 100000:
                return f"毛重吨数 {gross_weight} 超出合理范围，请核实"
        return None

    def get_confirmed_batches(self) -> list[dict[str, Any]]:
        """获取所有已确认的批次，供取样分样模块查询。"""
        return [row for row in store.rows(self.MODULE) if row.get("status") == "已确认"]

    def batch_summary_by_mine(self) -> dict[str, Any]:
        """按矿源地统计批次接收情况。"""
        rows = store.rows(self.MODULE)
        by_mine = {}
        for row in rows:
            mine = row.get("矿源地", "未知")
            if mine not in by_mine:
                by_mine[mine] = {"total": 0, "confirmed": 0, "draft": 0, "abnormal": 0}
            by_mine[mine]["total"] += 1
            if row.get("status") == "已确认":
                by_mine[mine]["confirmed"] += 1
            elif row.get("status") == "草稿":
                by_mine[mine]["draft"] += 1
            if row.get("abnormal"):
                by_mine[mine]["abnormal"] += 1
        return by_mine