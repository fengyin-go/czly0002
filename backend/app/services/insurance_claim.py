"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class InsuranceClaimService(BaseModuleService):
    MODULE = "insurance_claim"
    ENTITY = "理赔单"
    OPERATION_TERM = "确认理赔"
    ACTION_HOLD = None
    LIST_FIELDS = ["保单项号", "出险原因", "估损金额", "理赔阶段", "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["保单项号", "出险原因", "估损金额"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认理赔": "已确认", "申请复核": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = []
