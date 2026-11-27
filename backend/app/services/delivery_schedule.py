"""发运计划领域服务：制定矿产品海运发运计划，连接合同交货期限与运输追踪。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, PostActionResult
from app.store import store


class DeliveryScheduleService(BaseModuleService):
    MODULE = "delivery_schedule"
    ENTITY = "发运计划"
    MODULE_LABEL = "发运计划"
    LIST_FIELDS = ["装港地点", "卸港地点", "计划船期", "承运方",
                   "合同关联", "货物品种", "预计装率", "航程天数",
                   "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["装港地点", "卸港地点", "计划船期", "承运方"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认发运": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    POST_ACTIONS = {
        "确认发运": [
            PostActionResult(target_module="transport_tracking", target_field="登记批号",
                            target_status="草稿",
                            side_effect="发运确认后通知运输追踪岗开始跟踪船位"),
        ],
    }
    CONSUMERS = [
        BusinessConsumer(module="transport_tracking", artifact="已确认的发运计划",
                        consumer_action="创建运输追踪记录", status_requirement="已确认"),
    ]

    PORTS = [
        "青岛港", "天津港", "上海港", "宁波舟山港", "深圳港",
        "日照港", "烟台港", "连云港", "湛江港", "防城港",
        "大连港", "营口港", "唐山港", "秦皇岛港",
    ]

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "确认发运":
            port_from = entry.get("装港地点", "")
            port_to = entry.get("卸港地点", "")
            if port_from == port_to:
                return "装港和卸港不能相同"
        return None

    def schedules_by_port(self, port: str) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        return [r for r in rows if port in (r.get("装港地点", ""), r.get("卸港地点", ""))]

    def upcoming_schedules(self) -> list[dict[str, Any]]:
        return [r for r in store.rows(self.MODULE) if r.get("status") == "已确认"]