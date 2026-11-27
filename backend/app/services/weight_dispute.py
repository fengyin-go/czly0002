"""重量争议领域服务：比对装港与到港重量，差异超出允许范围时触发争议，连接运输追踪与复检申请。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, CrossModuleRule, PostActionResult
from app.store import store
from app.services.business import BusinessOrchestrator


class WeightDisputeService(BaseModuleService):
    MODULE = "weight_dispute"
    ENTITY = "重量争议"
    MODULE_LABEL = "重量争议"
    LIST_FIELDS = ["批次编号", "装港重量", "到港重量", "差异比例",
                   "允许偏差", "争议判定", "装港参照", "到港参照",
                   "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["批次编号", "装港重量", "到港重量"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认争议": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    CROSS_MODULE_RULES = [
        CrossModuleRule(
            source_module="transport_tracking", match_field="批次编号", source_field="登记批号",
            required_status="已确认",
            failure_message="运输追踪记录尚未确认到港位置，不能比对重量",
        ),
    ]
    POST_ACTIONS = {
        "确认争议": [
            PostActionResult(target_module="recheck_apply", target_field="争议批次",
                            target_status="草稿",
                            side_effect="重量争议确认后通知复检申请岗准备复检流程"),
        ],
    }
    CONSUMERS = [
        BusinessConsumer(module="recheck_apply", artifact="已确认的重量争议记录",
                        consumer_action="发起复检申请", status_requirement="已确认"),
    ]

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "确认争议":
            try:
                load_w = float(entry.get("装港重量", 0))
                dis_w = float(entry.get("到港重量", 0))
                tolerance = float(entry.get("允许偏差", 0.5))
            except (ValueError, TypeError):
                return "重量参数不是有效数字"
            if load_w <= 0 or dis_w <= 0:
                return "重量必须为正数"
            comparison = BusinessOrchestrator.compare_weight(load_w, dis_w, tolerance)
            if not comparison.get("disputed"):
                return f"装港{load_w}t与到港{dis_w}t差异在允许偏差{tolerance}%内，不构成争议"
        return None

    def auto_compare(self, batch_id: str) -> dict[str, Any]:
        """自动比对装港到港重量。"""
        disputes = store.find_all_by_field(self.MODULE, "批次编号", batch_id)
        if not disputes:
            return {"error": "未找到该批次的重量记录"}
        d = disputes[0]
        try:
            load_w = float(d.get("装港重量", 0))
            dis_w = float(d.get("到港重量", 0))
            tolerance = float(d.get("允许偏差", 0.5))
        except (ValueError, TypeError):
            return {"error": "重量数据格式错误"}
        return BusinessOrchestrator.compare_weight(load_w, dis_w, tolerance)

    def dispute_statistics(self) -> dict[str, Any]:
        rows = store.rows(self.MODULE)
        disputed = [r for r in rows if r.get("争议判定") == "是"]
        return {"total_compares": len(rows),
                "disputed": len(disputed),
                "dispute_rate": f"{len(disputed)/len(rows)*100:.1f}%" if rows else "0%"}