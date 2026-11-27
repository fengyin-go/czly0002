"""运输追踪领域服务：跟踪海运船位、到港时间，连接发运计划与重量争议，在途数据用于套保决策。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, CrossModuleRule, PostActionResult
from app.store import store
from app.services.business import BusinessOrchestrator


class TransportTrackingService(BaseModuleService):
    MODULE = "transport_tracking"
    ENTITY = "运输追踪"
    MODULE_LABEL = "运输追踪"
    LIST_FIELDS = ["船名航次", "当前位置", "预计到达", "追踪时刻",
                   "航速节", "距离目的地海里", "ETA变更", "延迟原因",
                   "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["船名航次", "当前位置", "预计到达"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"更新位置": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    CROSS_MODULE_RULES = [
        CrossModuleRule(
            source_module="delivery_schedule", match_field="登记批号", source_field="登记批号",
            required_status="已确认",
            failure_message="发运计划尚未确认，不能开始运输追踪",
        ),
    ]
    POST_ACTIONS = {
        "确认结果": [
            PostActionResult(target_module="weight_dispute", target_field="批次编号",
                            target_status="草稿",
                            side_effect="到港后通知重量比对岗执行装港到港重量比对"),
        ],
        "标记异常": [
            PostActionResult(target_module="hedging_plan", target_field=None,
                            target_status="待确认",
                            side_effect="运输异常触发套保评估"),
        ],
    }
    CONSUMERS = [
        BusinessConsumer(module="weight_dispute", artifact="到港的运输追踪记录",
                        consumer_action="比对装港到港重量", status_requirement="已确认"),
        BusinessConsumer(module="hedging_plan", artifact="运输在途风险评估",
                        consumer_action="创建或调整套保计划", status_requirement="已确认"),
    ]

    TRANSPORT_STATUSES = ["已离港", "航行中", "锚地等待", "已到港", "已卸货"]

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "更新位置":
            position = entry.get("当前位置", "")
            if not position:
                return "当前位置不能为空"
        return None

    def active_transports(self) -> list[dict[str, Any]]:
        return [r for r in store.rows(self.MODULE) if r.get("status") != "已撤回"]

    def transport_risk_assessment(self, transport_id: int) -> dict[str, Any]:
        """评估运输在途风险。"""
        transport = store.find(self.MODULE, transport_id)
        if not transport:
            return {"error": "运输记录不存在"}
        return BusinessOrchestrator.estimate_transport_risk(transport)

    def transport_summary(self) -> dict[str, Any]:
        rows = store.rows(self.MODULE)
        return {"total_transports": len(rows),
                "active": sum(1 for r in rows if r.get("status") != "已撤回"),
                "abnormal": sum(1 for r in rows if r.get("abnormal"))}