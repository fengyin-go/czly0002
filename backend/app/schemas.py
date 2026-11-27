"""通用接口契约；模块字段由领域服务持有，不再为每个模块复制一份模型类。"""
from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageResult(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int = 1
    size: int = 20


class ActionResult(BaseModel):
    ok: bool
    message: str
    entry: dict[str, Any] | None = None
    side_effects: list[dict[str, Any]] = Field(default_factory=list)


class EntryPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    remark: str | None = None


class ActionPayload(BaseModel):
    action: str
    remark: str | None = None


class CrossModuleRequest(BaseModel):
    """跨模块业务操作请求。"""
    from_module: str
    from_entry_id: int
    to_module: str
    action: str
    values: dict[str, Any] = Field(default_factory=dict)


class SettleCalcRequest(BaseModel):
    """结算计算请求：根据品位、合同条款和行情计算结算金额。"""
    batch_id: str | None = None
    contract_id: str | None = None
    grade_level: str | None = None
    spot_price: float | None = None
    dry_ton: float | None = None
    price_coefficient: float | None = None


class SettleCalcResult(BaseModel):
    """结算计算结果。"""
    settle_amount: float
    dry_ton: float
    price_coefficient: float
    grade_level: str
    spot_price: float
    formula: str


class WeightCompareRequest(BaseModel):
    """装港/到港重量比对请求。"""
    batch_id: str
    load_weight: float
    discharge_weight: float
    tolerance_percent: float = 0.5


class WeightCompareResult(BaseModel):
    """重量比对结果。"""
    batch_id: str
    load_weight: float
    discharge_weight: float
    difference: float
    difference_percent: float
    disputed: bool
    reason: str


class GradeJudgmentRequest(BaseModel):
    """品位判定请求。"""
    assay_result_id: int
    element: str
    measured_value: float
    unit: str


class GradeJudgmentResult(BaseModel):
    """品位判定结果。"""
    assay_result_id: int
    element: str
    measured_value: float
    grade_level: str
    standard_reference: str
    threshold_min: float
    threshold_max: float
    judgment: str


class InvoiceAuditRequest(BaseModel):
    """发票审核请求。"""
    settle_id: int
    invoice_amount: float
    tax_amount: float
    invoice_date: str


class CrossModuleStatus(BaseModel):
    """跨模块状态查询结果。"""
    entry: dict[str, Any]
    upstream: dict[str, list[dict[str, Any]]]
    downstream: dict[str, list[dict[str, Any]]]


class CapacityReport(BaseModel):
    """容量检查报告。"""
    total_modules: int
    total_entries: int
    total_lines: int
    cross_module_flows: int
    business_actions: int
    status_transitions: int
    pattern_count: int
    seat_capacity: int
    details: dict[str, Any]