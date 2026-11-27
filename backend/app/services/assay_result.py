"""检测结果领域服务：录入样品检测数值，连接检验项目与品位判定。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, CrossModuleRule, PostActionResult
from app.store import store


class AssayResultService(BaseModuleService):
    MODULE = "assay_result"
    ENTITY = "检测结果"
    MODULE_LABEL = "检测结果"
    LIST_FIELDS = ["检验编号", "检测数值", "计量单位", "检测人员",
                   "检测日期", "仪器编号", "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["检验编号", "检测数值", "计量单位", "检测人员"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认结果": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    ACTION_HOLD = {'action': '确认结果', 'source': 'assay_item', 'match_field': '检验编号',
                   'source_status': '草稿',
                   'message': '对应检验项目尚未确认，不能确认检测结果'}

    CROSS_MODULE_RULES = [
        CrossModuleRule(
            source_module="assay_item", match_field="检验编号", source_field="检验编号",
            required_status="已确认",
            failure_message="检验项目 {value} 尚未确认，需先确认检验项目",
        ),
    ]
    POST_ACTIONS = {
        "确认结果": [
            PostActionResult(target_module="grade_judgment", target_field="检验编号",
                            target_status="待确认",
                            side_effect="检测结果确认后通知品位判定岗判定品位等级"),
        ],
    }
    CONSUMERS = [
        BusinessConsumer(module="grade_judgment", artifact="已确认的检测数值",
                        consumer_action="判定品位等级", status_requirement="已确认"),
    ]

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "确认结果":
            try:
                value = float(entry.get("检测数值", 0))
            except (ValueError, TypeError):
                return f"检测数值「{entry.get('检测数值')}」不是有效数字"
            if value < 0:
                return "检测数值不能为负"
        return None

    def results_by_assay_id(self, assay_id: str) -> list[dict[str, Any]]:
        return store.find_all_by_field(self.MODULE, "检验编号", assay_id)

    def assay_statistics(self) -> dict[str, Any]:
        rows = store.rows(self.MODULE)
        return {"total_results": len(rows),
                "confirmed": sum(1 for r in rows if r.get("status") == "已确认"),
                "abnormal": sum(1 for r in rows if r.get("abnormal"))}