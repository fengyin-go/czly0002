"""复检申请领域服务：重量或品质争议触发复检，连接重量争议和原有检验流程。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, CrossModuleRule, PostActionResult
from app.store import store


class RecheckApplyService(BaseModuleService):
    MODULE = "recheck_apply"
    ENTITY = "复检申请"
    MODULE_LABEL = "复检申请"
    LIST_FIELDS = ["原检验编号", "争议批次", "复检方法", "申请人员",
                   "触发原因", "仲裁机构", "优先级", "截止日期",
                   "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["原检验编号", "争议批次", "复检方法", "申请人员"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认复检": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    CROSS_MODULE_RULES = [
        CrossModuleRule(
            source_module="weight_dispute", match_field="争议批次", source_field="批次编号",
            required_status="已确认",
            failure_message="重量争议尚未确认，不能发起复检",
        ),
    ]
    POST_ACTIONS = {
        "确认复检": [
            PostActionResult(target_module="assay_result", target_field="检验编号",
                            target_status="待确认",
                            side_effect="复检确认后通知检测实验室对争议样品重新检测"),
        ],
    }
    CONSUMERS = [
        BusinessConsumer(module="assay_result", artifact="复检申请编号",
                        consumer_action="重新检测争议样品", status_requirement="已确认"),
    ]

    ARBITRATION_BODIES = [
        "中国检验认证集团(CCIC)", "SGS通标", "Alex Stewart",
        "AHK集团", "Inspectorate", "北京矿冶研究院",
    ]
    RECHECK_METHODS = [
        "仲裁分析法", "第三方独立取样复检", "联合取样复检",
        "留存样品复检", "现场联合检验",
    ]

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "确认复检":
            method = entry.get("复检方法", "")
            if method and method not in self.RECHECK_METHODS:
                return f"复检方法「{method}」不在可用方法列表中"
        return None

    def pending_rechecks(self) -> list[dict[str, Any]]:
        return [r for r in store.rows(self.MODULE) if r.get("pending")]

    def recheck_by_batch(self, batch_id: str) -> list[dict[str, Any]]:
        return store.find_all_by_field(self.MODULE, "争议批次", batch_id)