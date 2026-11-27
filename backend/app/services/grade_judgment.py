"""品位判定领域服务：根据检测结果对照国家标准判定矿石品位等级，连接检测结果与结算计算。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, BusinessConsumer, CrossModuleRule, PostActionResult
from app.store import store
from app.services.business import BusinessOrchestrator


class GradeJudgmentService(BaseModuleService):
    MODULE = "grade_judgment"
    ENTITY = "品位判定"
    MODULE_LABEL = "品位判定"
    LIST_FIELDS = ["批次编号", "检验编号", "品位等级", "判定基准", "判定人员",
                   "测定数值", "元素名称", "责任岗位", "登记批号", "业务版本", "补充说明"]
    REQUIRED_FIELDS = ["批次编号", "检验编号", "品位等级", "判定人员"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认判定": "已确认", "标记异常": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["标记异常"]

    ACTION_HOLD = {'action': '确认判定', 'source': 'assay_result', 'match_field': '检验编号',
                   'source_status': '草稿',
                   'message': '对应检验项目还有未确认的检测结果，当前不能判定品位'}

    CROSS_MODULE_RULES = [
        CrossModuleRule(
            source_module="assay_result", match_field="检验编号", source_field="检验编号",
            required_status="已确认",
            failure_message="检测结果 {value} 尚未确认，需先确认检测数值",
        ),
    ]
    POST_ACTIONS = {
        "确认判定": [
            PostActionResult(target_module="settle_calc", target_field="合同编号",
                            target_status="草稿",
                            side_effect="品位判定确认后通知结算岗计算结算金额"),
        ],
    }
    CONSUMERS = [
        BusinessConsumer(module="contract_term", artifact="已判定的品位等级",
                        consumer_action="匹配合同条款与计价基准", status_requirement="已确认"),
        BusinessConsumer(module="settle_calc", artifact="品位等级与检测数值",
                        consumer_action="×计价系数×结算干吨=结算金额", status_requirement="已确认"),
    ]

    GRADE_STANDARDS = {
        "铜": {"优级": (30, 100), "一级": (25, 30), "二级": (20, 25),
               "三级": (15, 20), "四级": (10, 15), "等外": (0, 10)},
        "锌": {"优级": (55, 100), "一级": (50, 55), "二级": (45, 50),
               "三级": (40, 45), "四级": (35, 40)},
        "铅": {"优级": (70, 100), "一级": (65, 70), "二级": (60, 65),
               "三级": (55, 60), "四级": (50, 55)},
    }

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        if action == "确认判定":
            element = entry.get("元素名称", "铜")
            grade = entry.get("品位等级", "")
            standard = self.GRADE_STANDARDS.get(element, self.GRADE_STANDARDS["铜"])
            if grade not in standard and grade != "未分级":
                return f"品位等级「{grade}」不在{self.GRADE_STANDARDS[element]}定义范围内"
        return None

    def auto_judge_grade(self, assay_result_id: int) -> dict[str, Any]:
        """根据检测结果自动判定品位。"""
        result = store.find("assay_result", assay_result_id)
        if not result:
            return {"error": "检测结果不存在"}
        item = store.find_by_field("assay_item", "检验编号", result.get("检验编号", ""))
        element = item.get("元素名称", "铜") if item else "铜"
        try:
            value = float(result.get("检测数值", 0))
        except (ValueError, TypeError):
            return {"error": "检测数值无效"}
        return BusinessOrchestrator.calculate_grade(value, element)

    def grade_distribution(self) -> dict[str, Any]:
        """品位等级分布统计。"""
        rows = store.rows(self.MODULE)
        dist = {}
        for row in rows:
            grade = row.get("品位等级", "未判定")
            dist.setdefault(grade, 0)
            dist[grade] += 1
        return {"total_judgments": len(rows), "by_grade": dist}