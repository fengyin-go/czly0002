"""检验项目领域服务：定义每批矿产品需检测的元素与方法，是检测流程的配置入口。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, CrossModuleRule, PostActionResult
from app.store import store


class AssayItemService(BaseModuleService):
    MODULE = "assay_item"
    ENTITY = "检验项目"
    MODULE_LABEL = "检验项目"
    LIST_FIELDS = ["检验编号", "元素名称", "检验方法", "检出限值",
                   "参考标准", "批次关联", "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["检验编号", "元素名称", "检验方法", "参考标准"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认项目": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    CROSS_MODULE_RULES = [
        CrossModuleRule(
            source_module="sample_divide", match_field="批次关联", source_field="批次编号",
            required_status="已确认",
            failure_message="对应分样记录尚未确认，不能确认检验项目",
        ),
    ]
    POST_ACTIONS = {
        "确认项目": [
            PostActionResult(target_module="assay_result", target_field="检验编号",
                            target_status="草稿",
                            side_effect="检验项目确认后，等待检测人员录入检测数值"),
        ],
    }
    CONSUMERS = [
        BusinessConsumer(module="assay_result", artifact="已确认的检验项目",
                        consumer_action="录入检测数值", status_requirement="已确认"),
    ]
    ELEMENTS = ["铜 Cu", "铅 Pb", "锌 Zn", "金 Au", "银 Ag", "硫 S", "铁 Fe",
                "砷 As", "镉 Cd", "汞 Hg", "氟 F", "镍 Ni", "钴 Co", "锡 Sn"]
    METHODS = ["原子吸收光谱法(AAS)", "电感耦合等离子体发射光谱法(ICP-OES)",
               "X射线荧光光谱法(XRF)", "火试金法", "滴定法", "比色法",
               "电感耦合等离子体质谱法(ICP-MS)", "碳硫分析仪法"]
    STANDARDS = ["GB/T 3884", "GB/T 8151", "GB/T 8152", "GB/T 14352",
                 "YS/T 461", "YS/T 555", "GB/T 4699", "SN/T 1793"]

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "确认项目":
            element = entry.get("元素名称", "")
            if element not in self.ELEMENTS:
                return f"元素「{element}」不在可检测元素列表中"
            method = entry.get("检验方法", "")
            if method not in self.METHODS:
                return f"检验方法「{method}」不在可用方法列表中"
        return None

    def items_by_batch(self, batch_id: str) -> list[dict[str, Any]]:
        return store.find_all_by_field(self.MODULE, "批次关联", batch_id)