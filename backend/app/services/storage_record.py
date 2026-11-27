"""堆场记录领域服务：记录矿产品在港口堆场的存放状态，异常事件触发保险理赔。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, PostActionResult
from app.store import store


class StorageRecordService(BaseModuleService):
    MODULE = "storage_record"
    ENTITY = "堆场记录"
    MODULE_LABEL = "堆场记录"
    LIST_FIELDS = ["堆场编号", "存放区域", "入库时刻", "保管人员",
                   "批次数", "总吨数", "品种清单", "库存状态",
                   "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["堆场编号", "存放区域", "入库时刻", "保管人员"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认入库": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    POST_ACTIONS = {
        "确认入库": [
            PostActionResult(target_module="insurance_claim", target_field="保单项号",
                            target_status="草稿",
                            side_effect="货物确认入库后更新保险标的覆盖范围"),
        ],
        "标记异常": [
            PostActionResult(target_module="insurance_claim", target_field="保单项号",
                            target_status="待确认",
                            side_effect="堆场异常触发保险报案流程"),
        ],
    }
    CONSUMERS = [
        BusinessConsumer(module="insurance_claim", artifact="堆场异常事件记录",
                        consumer_action="发起保险理赔", status_requirement="异常"),
    ]

    STORAGE_AREAS = [
        "A区-铜精矿专用", "B区-锌精矿专用", "C区-铅精矿专用",
        "D区-混合矿种", "E区-危化品隔离", "F区-待检区",
    ]
    STORAGE_STATUSES = ["正常存放", "出险", "转堆中", "清场中"]

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "确认入库":
            area = entry.get("存放区域", "")
            if area and area not in self.STORAGE_AREAS:
                return f"存放区域「{area}」不在可用区域清单中"
        return None

    def storage_by_area(self, area: str) -> list[dict[str, Any]]:
        return store.find_all_by_field(self.MODULE, "存放区域", area)

    def active_storage_risk(self) -> list[dict[str, Any]]:
        return [r for r in store.rows(self.MODULE) if r.get("库存状态") == "出险"]

    def inventory_summary(self) -> dict[str, Any]:
        rows = store.rows(self.MODULE)
        return {"total_sites": len(rows),
                "active": sum(1 for r in rows if r.get("库存状态") == "正常存放"),
                "at_risk": sum(1 for r in rows if r.get("库存状态") == "出险"),
                "total_tons": sum(float(r.get("总吨数", 0) or 0) for r in rows)}