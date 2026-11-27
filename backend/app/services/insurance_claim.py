"""保险理赔领域服务：堆场事故或运输事故触发保险理赔流程，连接堆场记录与风控管理。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, CrossModuleRule
from app.store import store


class InsuranceClaimService(BaseModuleService):
    MODULE = "insurance_claim"
    ENTITY = "理赔单"
    MODULE_LABEL = "保险理赔"
    LIST_FIELDS = ["保单项号", "出险原因", "估损金额", "理赔阶段",
                   "出险日期", "定损金额", "赔付比例", "赔款状态",
                   "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["保单项号", "出险原因", "估损金额"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认理赔": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    CROSS_MODULE_RULES = [
        CrossModuleRule(
            source_module="storage_record", match_field="保单项号", source_field="堆场编号",
            required_status="已确认",
            failure_message="堆场记录尚未确认入库，不能发起理赔",
        ),
    ]
    CONSUMERS = [
        BusinessConsumer(module="counterparty_info", artifact="理赔金额",
                        consumer_action="调整交易对手风险评级", status_requirement="已确认"),
    ]

    CLAIM_STAGES = [
        "报案", "查勘", "定损", "理算", "赔付审批", "结案",
    ]
    CLAIM_REASONS = [
        "短量", "水湿", "结块", "混矿", "污染",
        "偷盗", "火灾", "台风", "地震", "装卸损",
    ]

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "确认理赔":
            stage = entry.get("理赔阶段", "")
            if stage and stage not in self.CLAIM_STAGES:
                return f"理赔阶段「{stage}」不在标准流程中"
            try:
                amount = float(entry.get("估损金额", 0) or 0)
            except (ValueError, TypeError):
                return "估损金额不是有效数字"
            if amount <= 0:
                return "估损金额必须为正数"
        return None

    @staticmethod
    def _is_existing_active_claim(storage: dict[str, Any]) -> bool:
        existing = store.find_all_by_field("insurance_claim", "保单项号",
                                           storage.get("堆场编号", ""))
        return any(c.get("status") not in ("已撤回",) for c in existing)

    def claims_by_stage(self, stage: str) -> list[dict[str, Any]]:
        return [r for r in store.rows(self.MODULE) if r.get("理赔阶段") == stage]

    def claim_summary(self) -> dict[str, Any]:
        rows = store.rows(self.MODULE)
        confirmed = [float(r.get("估损金额", 0) or 0) for r in rows
                    if r.get("status") == "已确认"]
        return {"total_claims": len(rows),
                "total_estimated": round(sum(confirmed), 2),
                "pending": sum(1 for r in rows if r.get("pending"))}