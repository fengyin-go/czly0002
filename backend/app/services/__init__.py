"""领域服务注册表：通用资源路由按模块 key 分派到独立业务服务。

跨模块数据流依赖关系：
  质检链：batch_receipt→sample_divide→assay_item→assay_result→grade_judgment
  结算链：grade_judgment→contract_term→price_quotation→settle_calc→invoice_audit→counterparty_info
  物流链：delivery_schedule→transport_tracking→weight_dispute→recheck_apply
  风控链：storage_record→insurance_claim; transport_tracking→hedging_plan; tender_board→batch_receipt
"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.batch_receipt import BatchReceiptService
from app.services.sample_divide import SampleDivideService
from app.services.assay_item import AssayItemService
from app.services.assay_result import AssayResultService
from app.services.grade_judgment import GradeJudgmentService
from app.services.contract_term import ContractTermService
from app.services.price_quotation import PriceQuotationService
from app.services.settle_calc import SettleCalcService
from app.services.weight_dispute import WeightDisputeService
from app.services.recheck_apply import RecheckApplyService
from app.services.delivery_schedule import DeliveryScheduleService
from app.services.invoice_audit import InvoiceAuditService
from app.services.insurance_claim import InsuranceClaimService
from app.services.counterparty_info import CounterpartyInfoService
from app.services.storage_record import StorageRecordService
from app.services.transport_tracking import TransportTrackingService
from app.services.hedging_plan import HedgingPlanService
from app.services.tender_board import TenderBoardService
from app.services.business import BusinessOrchestrator

SERVICES: dict[str, BaseModuleService] = {
    "batch_receipt": BatchReceiptService(),
    "sample_divide": SampleDivideService(),
    "assay_item": AssayItemService(),
    "assay_result": AssayResultService(),
    "grade_judgment": GradeJudgmentService(),
    "contract_term": ContractTermService(),
    "price_quotation": PriceQuotationService(),
    "settle_calc": SettleCalcService(),
    "weight_dispute": WeightDisputeService(),
    "recheck_apply": RecheckApplyService(),
    "delivery_schedule": DeliveryScheduleService(),
    "invoice_audit": InvoiceAuditService(),
    "insurance_claim": InsuranceClaimService(),
    "counterparty_info": CounterpartyInfoService(),
    "storage_record": StorageRecordService(),
    "transport_tracking": TransportTrackingService(),
    "hedging_plan": HedgingPlanService(),
    "tender_board": TenderBoardService(),
}

BUSINESS = BusinessOrchestrator()


def service_for(module: str) -> BaseModuleService | None:
    return SERVICES.get(module)