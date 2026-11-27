"""模块服务基类：共享查询、登记、动作和统计骨架，支持跨模块业务校验和钩子。

跨模块数据流依赖关系：
  batch_receipt → sample_divide（批次确认后才能分样）
  sample_divide → assay_result（分样后创建检测）
  assay_item → assay_result（检验项目确认后录入检测数值）
  assay_result → grade_judgment（检测结果确认后判定品位）
  grade_judgment → contract_term → settle_calc（品位×计价系数×结算干吨=结算金额）
  price_quotation → settle_calc（现货价格影响计价系数）
  delivery_schedule → transport_tracking → weight_dispute（装港/到港重量比对）
  weight_dispute → recheck_apply（争议触发复检）
  settle_calc → invoice_audit → counterparty_info（结算→开票→信用校验）
  transport_tracking → hedging_plan（运输在途风险管理）
  storage_record → insurance_claim（堆场事故触发理赔）
  tender_board → batch_receipt（中标后创建批次）
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from app.store import store


@dataclass
class CrossModuleRule:
    """跨模块前置校验规则：当前模块执行动作前，必须先检查另一模块的状态。"""
    source_module: str          # 依赖的数据源模块
    match_field: str            # 用于匹配的字段（如 '批次编号'）
    source_field: str           # 源模块中对应的匹配字段
    required_status: str        # 源记录必须达到的状态
    failure_message: str        # 校验失败时的提示信息

@dataclass
class PostActionResult:
    """动作执行后的跨模块副作用描述。"""
    target_module: str          # 受影响的目标模块
    target_field: str           # 目标模块中的关联字段
    target_status: str | None   # 需要更新的目标状态（可选）
    side_effect: str            # 副作用描述

@dataclass
class BusinessConsumer:
    """下游消费者：其他模块如何消费本模块产出的数据。"""
    module: str                 # 消费者模块名
    artifact: str               # 消费的数据产物
    consumer_action: str        # 消费动作
    status_requirement: str     # 消费时需要的数据状态

class BaseModuleService:
    MODULE = ""
    ENTITY = ""
    MODULE_LABEL = ""
    LIST_FIELDS: list[str] = []
    REQUIRED_FIELDS: list[str] = []
    STATUS_ORDER: list[str] = []
    ACTION_RULES: dict[str, str] = {}
    NEGATIVE_ACTIONS: list[str] = []
    ACTION_HOLD = None

    # v2 新增：跨模块依赖
    CROSS_MODULE_RULES: list[CrossModuleRule] = []
    POST_ACTIONS: dict[str, list[PostActionResult]] = {}
    CONSUMERS: list[BusinessConsumer] = []

    # v2 新增：业务计算钩子
    _calculate_hooks: dict[str, Callable[..., Any]] = {}

    def list_entries(
        self,
        *,
        filters: dict[str, str] | None = None,
        keyword: str | None = None,
        status: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        rows = list(store.rows(self.MODULE))
        for field, expected in (filters or {}).items():
            if field in self.LIST_FIELDS:
                rows = [
                    row for row in rows
                    if expected.casefold() in str(row.get(field, "")).casefold()
                ]
        if keyword and self.LIST_FIELDS:
            field = self.LIST_FIELDS[0]
            rows = [row for row in rows if keyword.casefold() in str(row.get(field, "")).casefold()]
        if status:
            rows = [row for row in rows if row.get("status") == status]
        total = len(rows)
        start = (page - 1) * size
        return rows[start:start + size], total

    def get_entry(self, entry_id: int) -> dict[str, Any] | None:
        return store.find(self.MODULE, entry_id)

    def create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        missing = [
            field for field in self.REQUIRED_FIELDS
            if not str(values.get(field) or "").strip()
        ]
        if missing:
            return None, missing
        rows = store.rows(self.MODULE)
        entry = {
            "id": max((int(row.get("id", 0)) for row in rows), default=0) + 1,
        }
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["status"] = self.STATUS_ORDER[0] if self.STATUS_ORDER else "草稿"
        entry["pending"] = True
        entry["abnormal"] = False
        rows.append(entry)
        return entry, []

    def validate_cross_module(self, entry: dict[str, Any], action: str) -> list[str]:
        """跨模块前置校验：检查所有 CROSS_MODULE_RULES 是否满足。"""
        errors = []
        for rule in self.CROSS_MODULE_RULES:
            match_value = entry.get(rule.match_field)
            if not match_value:
                errors.append(f"缺少{rule.match_field}，无法校验{rule.source_module}")
                continue
            source_rows = store.rows(rule.source_module)
            found = False
            for src_row in source_rows:
                if str(src_row.get(rule.source_field, "")) == str(match_value):
                    if src_row.get("status") == rule.required_status:
                        found = True
                        break
            if not found:
                errors.append(rule.failure_message.format(value=match_value))
        return errors

    def run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str, list[PostActionResult]]:
        """执行动作：先检查基本规则，再检查跨模块依赖，最后执行并返回副作用。"""
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档", []
        target = self.ACTION_RULES.get(action)
        if target is None:
            return None, f"动作「{action}」不属于{self.MODULE}可执行范围", []

        # 内联 action_hold 检查
        hold = self.ACTION_HOLD
        if hold and action == hold['action']:
            field = hold['match_field']
            if not entry.get(field):
                return None, f"缺少{field}，无法核验", []
            if any(row.get(field) == entry[field] and row['status'] == hold['source_status']
                   for row in store.rows(hold['source'])):
                return None, hold['message'], []

        # 跨模块前置校验
        cross_errors = self.validate_cross_module(entry, action)
        if cross_errors:
            return None, "；".join(cross_errors), []

        # 业务级自定义校验（子类可覆写）
        business_error = self._pre_action_check(entry, action)
        if business_error:
            return None, business_error, []

        # 执行状态流转
        old_status = entry.get("status")
        entry["status"] = target
        entry["pending"] = target != self.STATUS_ORDER[-1]
        entry["abnormal"] = action in self.NEGATIVE_ACTIONS

        # 收集跨模块副作用
        side_effects = list(self.POST_ACTIONS.get(action, []))

        # 子类可追加业务副作用
        custom_effects = self._post_action_effects(entry, action, old_status)
        side_effects.extend(custom_effects)

        # 执行副作用：更新下游模块
        for effect in side_effects:
            self._apply_side_effect(entry, effect)

        return entry, f"{self.ENTITY}已{action}", side_effects

    def _pre_action_check(self, entry: dict[str, Any], action: str) -> str | None:
        """子类覆写：在状态流转前执行业务校验。返回错误信息或 None 表示通过。"""
        return None

    def _post_action_effects(self, entry: dict[str, Any], action: str, old_status: str | None) -> list[PostActionResult]:
        """子类覆写：在状态流转后返回额外的跨模块副作用。"""
        return []

    def _apply_side_effect(self, source_entry: dict[str, Any], effect: PostActionResult) -> None:
        """将副作用应用到目标模块。"""
        target_rows = store.rows(effect.target_module)
        src_value = source_entry.get(effect.target_field)
        if not src_value:
            return
        for row in target_rows:
            if str(row.get(effect.target_field, "")) == str(src_value):
                if effect.target_status is not None:
                    row["status"] = effect.target_status
                    row["pending"] = False
                    row["abnormal"] = row.get("abnormal", False)

    def domain_snapshot(self) -> dict[str, Any]:
        """返回本模块的状态统计与业务对象，供其他模块读取。"""
        rows = store.rows(self.MODULE)
        by_status = {
            status: sum(1 for row in rows if row.get("status") == status)
            for status in self.STATUS_ORDER
        }
        return {
            "module": self.MODULE,
            "entity": self.ENTITY,
            "artifact": f"{self.ENTITY}状态记录",
            "count": len(rows),
            "by_status": by_status,
            "abnormal": sum(1 for row in rows if row.get("abnormal")),
            "consumers": [
                {"module": c.module, "artifact": c.artifact, "action": c.consumer_action}
                for c in self.CONSUMERS
            ],
        }

    def get_consumer_modules(self) -> list[str]:
        """获取消费本模块数据的下游模块列表。"""
        return [c.module for c in self.CONSUMERS]

    def get_dependency_modules(self) -> list[str]:
        """获取本模块依赖的上游模块列表。"""
        return list({r.source_module for r in self.CROSS_MODULE_RULES})

    def cross_module_status(self, entry_id: int) -> dict[str, Any]:
        """获取一条记录及其上下游模块关联状态。"""
        entry = self.get_entry(entry_id)
        if not entry:
            return {"error": f"{self.ENTITY} {entry_id} 不存在"}
        result = {"entry": entry, "upstream": {}, "downstream": {}}
        for rule in self.CROSS_MODULE_RULES:
            match_value = entry.get(rule.match_field)
            if match_value:
                src_rows = [
                    row for row in store.rows(rule.source_module)
                    if str(row.get(rule.source_field, "")) == str(match_value)
                ]
                result["upstream"][rule.source_module] = src_rows
        for consumer in self.CONSUMERS:
            related = [
                row for row in store.rows(consumer.module)
                if any(str(row.get(field, "")) == str(entry.get(field, ""))
                       for field in self.LIST_FIELDS if entry.get(field))
            ]
            result["downstream"][consumer.module] = related
        return result