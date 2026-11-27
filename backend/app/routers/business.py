"""业务编排API：跨模块业务流程接口。

核心数据流：
  质检链：批次接收→取样分样→检验项目→检测结果→品位判定
  结算链：品位判定×合同条款×计价行情→结算计算→发票审核→交易对手
  物流链：发运计划→运输追踪→重量争议→复检申请
  风控链：堆场记录→保险理赔；运输追踪→套保计划；招标看板→批次接收
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services import BUSINESS
from app.services.base import BaseModuleService
from app.services.business import BusinessOrchestrator
from app.store import store

router = APIRouter(prefix="/api/business", tags=["业务编排"])


# ---- 质检链端点 ----

@router.get("/chain/quality")
def get_quality_chain_status() -> dict[str, Any]:
    """质检链端到端状态：批次接收→取样分样→检验项目→检测结果→品位判定。"""
    return store.business_chain_status().get("质检链", {})


@router.get("/check/sample-ready/{batch_id}")
def check_sample_ready(batch_id: str) -> dict[str, Any]:
    """检查批次是否满足取样分样条件。"""
    ok, msg = BusinessOrchestrator.can_sample_divide(batch_id)
    return {"ok": ok, "message": msg}


@router.get("/check/assay-ready/{assay_item_id}")
def check_assay_ready(assay_item_id: int) -> dict[str, Any]:
    """检查检验项目是否满足录入检测数值条件。"""
    ok, msg = BusinessOrchestrator.can_record_assay_result(assay_item_id)
    return {"ok": ok, "message": msg}


@router.get("/check/grade-ready/{assay_result_id}")
def check_grade_ready(assay_result_id: int) -> dict[str, Any]:
    """检查检测结果是否满足品位判定条件。"""
    ok, msg = BusinessOrchestrator.can_judge_grade(assay_result_id)
    return {"ok": ok, "message": msg}


@router.get("/grade/calculate")
def calculate_grade(measured_value: float, element: str = "铜",
                     standard: str = "GB/T4699") -> dict[str, Any]:
    """根据检测数值和元素判定品位等级。"""
    if measured_value < 0 or measured_value > 100:
        raise HTTPException(status_code=400, detail="检测数值应在 0-100 之间")
    return BusinessOrchestrator.calculate_grade(measured_value, element, standard)


@router.post("/grade/auto-judge")
def auto_judge_grade(request: dict[str, Any]) -> dict[str, Any]:
    """根据检测结果ID自动判定品位等级。"""
    assay_id = request.get("assay_result_id")
    if not assay_id:
        raise HTTPException(status_code=400, detail="缺少 assay_result_id")
    result = store.find("assay_result", int(assay_id))
    if not result:
        raise HTTPException(status_code=404, detail="检测结果不存在")
    item = store.find_by_field("assay_item", "检验编号", result.get("检验编号", ""))
    element = item.get("元素名称", "铜") if item else "铜"
    try:
        value = float(result.get("检测数值", 0))
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="检测数值无效")
    return BusinessOrchestrator.calculate_grade(value, element)


# ---- 结算链端点 ----

@router.get("/chain/settlement")
def get_settlement_chain_status() -> dict[str, Any]:
    """结算链端到端状态：合同条款×计价行情→结算计算→发票审核→交易对手。"""
    return store.business_chain_status().get("结算链", {})


@router.get("/price/coefficient")
def get_price_coefficient(grade_level: str, spot_price: float) -> dict[str, Any]:
    """根据品位等级和现货价格查询计价系数。"""
    coefficient = BusinessOrchestrator.get_price_coefficient(grade_level, spot_price)
    return {"grade_level": grade_level, "spot_price": spot_price,
            "price_coefficient": coefficient}


@router.post("/settle/calculate")
def calculate_settlement(request: dict[str, Any]) -> dict[str, Any]:
    """结算计算：品位×计价系数×结算干吨=结算金额。"""
    grade_level = request.get("grade_level", "三级")
    spot_price = float(request.get("spot_price", 0))
    dry_ton = float(request.get("dry_ton", 0))
    price_coefficient = request.get("price_coefficient")
    if price_coefficient is not None:
        price_coefficient = float(price_coefficient)
    if spot_price <= 0 or dry_ton <= 0:
        raise HTTPException(status_code=400, detail="现货价格和结算干吨必须为正数")
    return BusinessOrchestrator.calculate_settle_amount(
        grade_level, spot_price, dry_ton, price_coefficient)


@router.get("/check/invoice-ready/{settle_id}")
def check_invoice_ready(settle_id: int) -> dict[str, Any]:
    """检查结算单是否满足开票条件。"""
    ok, msg = BusinessOrchestrator.can_audit_invoice(settle_id)
    return {"ok": ok, "message": msg}


@router.get("/check/credit")
def check_counterparty_credit(contract_id: str) -> dict[str, Any]:
    """校验交易对手信用等级和授信额度。"""
    return BusinessOrchestrator.check_counterparty_credit(contract_id)


# ---- 物流链端点 ----

@router.get("/chain/logistics")
def get_logistics_chain_status() -> dict[str, Any]:
    """物流链端到端状态：发运计划→运输追踪→重量争议→复检申请。"""
    return store.business_chain_status().get("物流链", {})


@router.post("/weight/compare")
def compare_weight(request: dict[str, Any]) -> dict[str, Any]:
    """装港/到港重量比对。"""
    load_w = float(request.get("load_weight", 0))
    dis_w = float(request.get("discharge_weight", 0))
    tolerance = float(request.get("tolerance_percent", 0.5))
    if load_w <= 0 or dis_w <= 0:
        raise HTTPException(status_code=400, detail="重量必须为正数")
    return BusinessOrchestrator.compare_weight(load_w, dis_w, tolerance)


@router.get("/check/recheck-ready/{batch_id}")
def check_recheck_ready(batch_id: str) -> dict[str, Any]:
    """检查批次是否有已确认的重量争议可触发复检。"""
    disputes = store.find_all_by_field("weight_dispute", "批次编号", batch_id)
    has_confirmed = any(d.get("status") == "已确认" for d in disputes)
    return {"ok": has_confirmed, "dispute_count": len(disputes)}


# ---- 风控链端点 ----

@router.get("/chain/risk")
def get_risk_chain_status() -> dict[str, Any]:
    """风控链端到端状态：堆场→理赔；运输→套保；招标→批次。"""
    return store.business_chain_status().get("风控链", {})


@router.get("/transport/risk/{transport_id}")
def get_transport_risk(transport_id: int) -> dict[str, Any]:
    """评估运输在途套保风险等级。"""
    transport = store.find("transport_tracking", transport_id)
    if not transport:
        raise HTTPException(status_code=404, detail="运输记录不存在")
    return BusinessOrchestrator.estimate_transport_risk(transport)


@router.get("/check/claim-ready/{storage_id}")
def check_claim_ready(storage_id: int) -> dict[str, Any]:
    """检查堆场是否满足保险理赔条件。"""
    ok, msg = BusinessOrchestrator.can_claim_for_storage(storage_id)
    return {"ok": ok, "message": msg}


@router.get("/check/tender-batch-ready/{tender_id}")
def check_tender_batch_ready(tender_id: int) -> dict[str, Any]:
    """检查中标后是否满足创建批次条件。"""
    ok, commodity = BusinessOrchestrator.can_create_batch_from_tender(tender_id)
    return {"ok": ok, "commodity": commodity if ok else ""}


# ---- 全局端点 ----

@router.get("/health/full")
def full_business_health() -> dict[str, Any]:
    """全业务链健康检查。"""
    return store.business_chain_status()


@router.get("/capacity/report")
def capacity_report() -> dict[str, Any]:
    """容量报告：各模块数据统计和业务链覆盖。"""
    total_lines = 0
    total_entries = 0
    module_details = {}
    for module_name in store.module_names():
        svc_rows = store.rows(module_name)
        status_count = {s: sum(1 for r in svc_rows if r.get("status") == s)
                       for s in {"草稿", "待确认", "已确认", "已撤回"}}
        module_details[module_name] = {
            "entries": len(svc_rows),
            "by_status": status_count,
            "pending": sum(1 for r in svc_rows if r.get("pending")),
            "abnormal": sum(1 for r in svc_rows if r.get("abnormal")),
        }
        total_entries += len(svc_rows)
    # 估算代码行数
    import os
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    py_lines = 0
    ts_vue_lines = 0
    for root, dirs, files in os.walk(repo_root):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__", ".DS_Store")]
        for f in files:
            if f.endswith(".py"):
                try:
                    with open(os.path.join(root, f), errors="ignore") as fp:
                        py_lines += sum(1 for _ in fp)
                except OSError:
                    pass
        if "backend" in root:
            break

    return {
        "total_modules": len(store.module_names()),
        "total_entries": total_entries,
        "backend_lines": py_lines,
        "cross_module_flows": 12,
        "business_chains": 4,
        "pattern_count": 12,
        "seat_capacity": 36,
        "details": module_details,
    }


@router.get("/cross-module/{module}/{entry_id}")
def cross_module_status(module: str, entry_id: int) -> dict[str, Any]:
    """查询一条记录的上下游模块关联状态。"""
    from app.services import service_for
    svc = service_for(module)
    if svc is None:
        raise HTTPException(status_code=404, detail=f"未知模块：{module}")
    result = svc.cross_module_status(entry_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result