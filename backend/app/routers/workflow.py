"""业务流程执行API：12条跨模块流程的端到端执行入口。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from app.services.workflow import executor as wf

router = APIRouter(prefix="/api/workflow", tags=["业务流程"])


@router.post("/quality/batch-to-sample")
def batch_to_sample_endpoint(request: dict[str, Any]) -> dict[str, Any]:
    batch_id = request.get("batch_id", "")
    if not batch_id:
        raise HTTPException(status_code=400, detail="缺少 batch_id")
    return wf.batch_receipt_to_sample_divide(batch_id, request.get("sample_values", {}))


@router.post("/quality/sample-to-result")
def sample_to_result_endpoint(request: dict[str, Any]) -> dict[str, Any]:
    assay_id = request.get("assay_item_id")
    if not assay_id:
        raise HTTPException(status_code=400, detail="缺少 assay_item_id")
    return wf.sample_to_assay_result(int(assay_id), request.get("result_values", {}))


@router.post("/quality/result-to-grade")
def result_to_grade_endpoint(request: dict[str, Any]) -> dict[str, Any]:
    result_id = request.get("assay_result_id")
    if not result_id:
        raise HTTPException(status_code=400, detail="缺少 assay_result_id")
    return wf.assay_result_to_grade_judgment(int(result_id))


@router.post("/settlement/grade-to-settle")
def grade_to_settle_endpoint(request: dict[str, Any]) -> dict[str, Any]:
    grade_entry = request.get("grade_entry", {})
    contract_id = request.get("contract_id", "")
    spot_price = float(request.get("spot_price", 0))
    dry_ton = float(request.get("dry_ton", 0))
    if not contract_id or spot_price <= 0 or dry_ton <= 0:
        raise HTTPException(status_code=400, detail="缺少合同编号或价格/干吨参数")
    return wf.grade_to_settlement(grade_entry, contract_id, spot_price, dry_ton)


@router.post("/settlement/settle-to-invoice")
def settle_to_invoice_endpoint(request: dict[str, Any]) -> dict[str, Any]:
    settle_id = request.get("settle_id")
    if not settle_id:
        raise HTTPException(status_code=400, detail="缺少 settle_id")
    return wf.settlement_to_invoice(int(settle_id), request.get("invoice_values", {}))


@router.post("/settlement/invoice-to-counterparty")
def invoice_to_counterparty_endpoint(request: dict[str, Any]) -> dict[str, Any]:
    contract_id = request.get("contract_id", "")
    if not contract_id:
        raise HTTPException(status_code=400, detail="缺少 contract_id")
    return wf.invoice_to_counterparty_check(contract_id)


@router.post("/logistics/schedule-to-transport")
def schedule_to_transport_endpoint(request: dict[str, Any]) -> dict[str, Any]:
    schedule_id = request.get("schedule_id")
    if not schedule_id:
        raise HTTPException(status_code=400, detail="缺少 schedule_id")
    return wf.schedule_to_transport(int(schedule_id), request.get("transport_values", {}))


@router.post("/logistics/transport-to-dispute")
def transport_to_dispute_endpoint(request: dict[str, Any]) -> dict[str, Any]:
    transport_id = request.get("transport_id")
    if not transport_id:
        raise HTTPException(status_code=400, detail="缺少 transport_id")
    return wf.transport_to_weight_dispute(int(transport_id), request.get("weight_values", {}))


@router.post("/logistics/dispute-to-recheck")
def dispute_to_recheck_endpoint(request: dict[str, Any]) -> dict[str, Any]:
    batch_id = request.get("batch_id", "")
    if not batch_id:
        raise HTTPException(status_code=400, detail="缺少 batch_id")
    return wf.dispute_to_recheck(batch_id, request.get("recheck_values", {}))


@router.post("/risk/storage-to-claim")
def storage_to_claim_endpoint(request: dict[str, Any]) -> dict[str, Any]:
    storage_id = request.get("storage_id")
    if not storage_id:
        raise HTTPException(status_code=400, detail="缺少 storage_id")
    return wf.storage_incident_to_claim(int(storage_id), request.get("claim_values", {}))


@router.post("/risk/transport-to-hedge")
def transport_to_hedge_endpoint(request: dict[str, Any]) -> dict[str, Any]:
    transport_id = request.get("transport_id")
    if not transport_id:
        raise HTTPException(status_code=400, detail="缺少 transport_id")
    return wf.transport_risk_to_hedging(int(transport_id), request.get("hedge_values", {}))


@router.post("/risk/tender-to-batch")
def tender_to_batch_endpoint(request: dict[str, Any]) -> dict[str, Any]:
    tender_id = request.get("tender_id")
    if not tender_id:
        raise HTTPException(status_code=400, detail="缺少 tender_id")
    return wf.tender_to_batch(int(tender_id), request.get("batch_values", {}))


@router.get("/chain/quality/{batch_id}")
def full_quality_chain(batch_id: str) -> dict[str, Any]:
    return wf.execute_full_quality_chain(batch_id)