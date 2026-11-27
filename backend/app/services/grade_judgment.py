"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class GradeJudgmentService(BaseModuleService):
    MODULE = "grade_judgment"
    ENTITY = "判定单"
    OPERATION_TERM = "确认判定"
    ACTION_HOLD = {'action': '确认判定', 'source': 'assay_result', 'match_field': '检验编号', 'source_status': '待确认', 'message': '对应检验项目还有未确认的检测结果，当前不能判定品位'}
    LIST_FIELDS = ["批次编号", "检验编号", "品位等级", "判定基准", "判定人员", "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["批次编号", "检验编号", "品位等级"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认判定": "已确认", "申请复核": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = []
