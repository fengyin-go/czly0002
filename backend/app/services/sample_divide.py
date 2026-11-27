"""取样分样领域服务：批次确认后取代表性样品分装编号，连接批次接收与检测流程。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, CrossModuleRule, PostActionResult
from app.store import store


class SampleDivideService(BaseModuleService):
    MODULE = "sample_divide"
    ENTITY = "分样单"
    MODULE_LABEL = "取样分样"
    LIST_FIELDS = ["批次编号", "取样方法", "分样份数", "取样人员",
                   "取样地点", "封样编号", "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["批次编号", "取样方法", "分样份数", "取样人员"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认分样": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    CROSS_MODULE_RULES = [
        CrossModuleRule(
            source_module="batch_receipt",
            match_field="批次编号",
            source_field="登记批号",
            required_status="已确认",
            failure_message="批次 {value} 尚未确认接收，不能进行取样分样",
        ),
    ]

    POST_ACTIONS = {
        "确认分样": [
            PostActionResult(
                target_module="assay_item",
                target_field="批次关联",
                target_status="待确认",
                side_effect="分样确认后通知检验项目岗根据分样单创建检验项目",
            ),
        ],
    }

    CONSUMERS = [
        BusinessConsumer(module="assay_item", artifact="已确认的分样单及样品编号",
                        consumer_action="创建检验项目", status_requirement="已确认"),
        BusinessConsumer(module="assay_result", artifact="分样单中样品份数与编号",
                        consumer_action="为每份样品录入检测数值", status_requirement="已确认"),
    ]

    SAMPLING_METHODS = [
        "分层取样法", "四分法缩分", "网格取样法", "随机取样法",
        "管式取样法", "机械自动取样", "手工铲取法", "截面取样法",
    ]

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "确认分样":
            parts_str = entry.get("分样份数", "1")
            try:
                parts = int(parts_str)
            except (ValueError, TypeError):
                return f"分样份数「{parts_str}」不是有效整数"
            if parts < 1:
                return "分样份数至少为 1"
            if parts > 100:
                return f"分样份数 {parts} 超出合理范围（最多100份）"
            method = entry.get("取样方法", "")
            if method not in self.SAMPLING_METHODS:
                return f"取样方法「{method}」不在可用方法列表中"
        return None

    def get_samples_by_batch(self, batch_id: str) -> list[dict[str, Any]]:
        """按批次编号获取所有分样记录。"""
        return store.find_all_by_field(self.MODULE, "批次编号", batch_id)

    def sample_statistics(self) -> dict[str, Any]:
        """取样分样统计：按取样方法分组。"""
        rows = store.rows(self.MODULE)
        by_method = {}
        for row in rows:
            method = row.get("取样方法", "其他")
            by_method.setdefault(method, 0)
            by_method[method] += 1
        return {
            "total_splits": len(rows),
            "by_method": by_method,
            "confirmed": sum(1 for r in rows if r.get("status") == "已确认"),
            "pending": sum(1 for r in rows if r.get("pending")),
        }