"""合同条款领域服务：定义采购合同的品种规格、计价基准、交货期限等条款，连接品位判定与结算计算。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, CrossModuleRule, PostActionResult
from app.store import store


class ContractTermService(BaseModuleService):
    MODULE = "contract_term"
    ENTITY = "合同"
    MODULE_LABEL = "合同条款"
    LIST_FIELDS = ["合同编号", "品种规格", "计价基准", "交货期限",
                   "数量吨数", "品质条款", "违约条款", "签约日期",
                   "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["合同编号", "品种规格", "计价基准", "交货期限"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认合同": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    CROSS_MODULE_RULES = [
        CrossModuleRule(
            source_module="grade_judgment", match_field="合同编号", source_field="批次编号",
            required_status="已确认",
            failure_message="品位判定尚未确认，不能确认合同条款",
        ),
    ]
    POST_ACTIONS = {
        "确认合同": [
            PostActionResult(target_module="settle_calc", target_field="合同编号",
                            target_status="草稿",
                            side_effect="合同确认后通知结算岗执行结算计算"),
        ],
    }
    CONSUMERS = [
        BusinessConsumer(module="settle_calc", artifact="合同编号与计价基准",
                        consumer_action="获取计价基准计算结算金额", status_requirement="已确认"),
        BusinessConsumer(module="invoice_audit", artifact="合同结算信息",
                        consumer_action="校验发票与合同一致性", status_requirement="已确认"),
    ]

    PRICE_BENCHMARKS = [
        "LME官方结算价", "SHFE当月合约结算价", "MB金属导报", "普氏报价",
        "亚洲金属网", "Fastmarkets MB", "双方协商价",
    ]

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "确认合同":
            benchmark = entry.get("计价基准", "")
            if benchmark and benchmark not in self.PRICE_BENCHMARKS:
                return f"计价基准「{benchmark}」不在可用基准列表中"
        return None

    def contracts_by_counterparty(self, counterparty: str) -> list[dict[str, Any]]:
        return store.find_all_by_field(self.MODULE, "品种规格", counterparty)

    def active_contracts(self) -> list[dict[str, Any]]:
        return [r for r in store.rows(self.MODULE) if r.get("status") == "已确认"]