"""业务编排器：实现 12 条跨模块业务数据流。

有色金属贸易质检与结算的核心业务流程：

质检链：批次接收 → 取样分样 → 检验项目登记 → 检测结果录入 → 品位判定
结算链：品位判定 → 合同条款匹配 → 计价行情查询 → 结算计算 → 发票审核 → 交易对手校验
物流链：发运计划 → 运输追踪 → 装港到港重量比对 → 重量争议 → 复检申请
风控链：堆场记录 → 保险理赔；运输在途 → 套保计划；招标看板 → 批次创建
"""
from __future__ import annotations

from typing import Any

from app.store import store


class BusinessOrchestrator:
    """跨模块业务编排器：串联模块间的状态流转与数据传递。"""

    # ---- 质检链 ----

    @staticmethod
    def can_sample_divide(batch_id: str) -> tuple[bool, str]:
        """检查批次是否满足取样分样的前提条件。"""
        batch_entry = store.find_by_field("batch_receipt", "登记批号", batch_id)
        if not batch_entry:
            return False, f"批次 {batch_id} 未在批次接收模块中找到"
        if batch_entry.get("status") != "已确认":
            return False, f"批次 {batch_id} 状态为「{batch_entry.get('status')}」，需先确认接收"
        return True, ""

    @staticmethod
    def can_record_assay_result(assay_item_id: int) -> tuple[bool, str]:
        """检查检验项目是否已确认，满足录入检测数值的条件。"""
        item = store.find("assay_item", assay_item_id)
        if not item:
            return False, f"检验项目 {assay_item_id} 不存在"
        if item.get("status") != "已确认":
            return False, f"检验项目 {assay_item_id} 状态为「{item.get('status')}」，需先确认检验项目"
        # 同时检查取样分样是否完成
        sample = store.find_by_field("sample_divide", "批次编号",
                                     item.get("检验编号", "").replace("ASSA", "SAMP"))
        if sample and sample.get("status") != "已确认":
            return False, f"对应取样分样记录尚未确认"
        return True, ""

    @staticmethod
    def can_judge_grade(assay_result_id: int) -> tuple[bool, str]:
        """检查检测结果是否已确认，满足品位判定条件。"""
        result = store.find("assay_result", assay_result_id)
        if not result:
            return False, f"检测结果 {assay_result_id} 不存在"
        if result.get("status") != "已确认":
            return False, f"检测结果 {assay_result_id} 状态为「{result.get('status')}」，需先确认检测结果"
        return True, ""

    @staticmethod
    def calculate_grade(measured_value: float, element: str,
                        standard: str = "GB/T4699") -> dict[str, Any]:
        """根据检测数值和国标基准判定矿石品位等级。"""
        # 铜精矿品位基准（YB112）
        copper_thresholds = {
            "优级": (30.0, 100.0),
            "一级": (25.0, 30.0),
            "二级": (20.0, 25.0),
            "三级": (15.0, 20.0),
            "四级": (10.0, 15.0),
            "等外": (0.0, 10.0),
        }
        # 锌精矿品位基准（YS/T 320）
        zinc_thresholds = {
            "优级": (55.0, 100.0),
            "一级": (50.0, 55.0),
            "二级": (45.0, 50.0),
            "三级": (40.0, 45.0),
            "四级": (35.0, 40.0),
        }
        # 铅精矿品位基准（YS/T 319）
        lead_thresholds = {
            "优级": (70.0, 100.0),
            "一级": (65.0, 70.0),
            "二级": (60.0, 65.0),
            "三级": (55.0, 60.0),
            "四级": (50.0, 55.0),
        }
        thresholds = {"铜": copper_thresholds, "锌": zinc_thresholds, "铅": lead_thresholds}.get(
            element, copper_thresholds
        )
        for grade, (lo, hi) in thresholds.items():
            if lo <= measured_value < hi:
                return {
                    "grade_level": grade,
                    "element": element,
                    "measured_value": measured_value,
                    "threshold_min": lo,
                    "threshold_max": hi,
                    "standard_reference": standard,
                    "judgment": f"{element}含量 {measured_value}% 判定为{grade}",
                }
        return {"grade_level": "未分级", "element": element, "measured_value": measured_value,
                "judgment": f"{element}含量 {measured_value}% 超出常规分级范围"}

    # ---- 结算链 ----

    @staticmethod
    def get_price_coefficient(grade_level: str, spot_price: float) -> float:
        """根据品位等级和现货价格查询计价系数。"""
        base_coefficients = {
            "优级": 0.96, "一级": 0.92, "二级": 0.88,
            "三级": 0.83, "四级": 0.78, "等外": 0.70,
        }
        base = base_coefficients.get(grade_level, 0.85)
        # 现货价格影响：价格越高，系数微调下浮
        if spot_price > 70000:
            base -= 0.02
        elif spot_price > 50000:
            base -= 0.01
        elif spot_price < 40000:
            base += 0.01
        return round(base, 4)

    @staticmethod
    def calculate_settle_amount(grade_level: str, spot_price: float,
                                 dry_ton: float, price_coefficient: float | None = None) -> dict[str, Any]:
        """结算计算：品位等级 × 计价系数 × 现货价格 × 结算干吨 = 结算金额。"""
        if price_coefficient is None:
            price_coefficient = BusinessOrchestrator.get_price_coefficient(grade_level, spot_price)
        settle_amount = round(grade_level_coefficient(grade_level) * price_coefficient * spot_price * dry_ton, 2)
        return {
            "settle_amount": settle_amount,
            "dry_ton": dry_ton,
            "price_coefficient": price_coefficient,
            "grade_level": grade_level,
            "spot_price": spot_price,
            "formula": f"{dry_ton}×{price_coefficient}×{spot_price} = {settle_amount}",
        }

    # ---- 物流链 ----

    @staticmethod
    def compare_weight(load_weight: float, discharge_weight: float,
                       tolerance_percent: float = 0.5) -> dict[str, Any]:
        """装港/到港重量比对：差异超出允许范围时触发争议。"""
        difference = abs(load_weight - discharge_weight)
        diff_percent = round(difference / load_weight * 100, 4) if load_weight > 0 else 0
        disputed = diff_percent > tolerance_percent
        reason = ""
        if disputed:
            if load_weight > discharge_weight:
                reason = f"装港{load_weight}t与到港{discharge_weight}t差异{diff_percent}%，超出允许{tolerance_percent}%，疑似运输损耗"
            else:
                reason = f"到港{discharge_weight}t大于装港{load_weight}t差异{diff_percent}%，超出允许{tolerance_percent}%，需核实"
        return {
            "load_weight": load_weight,
            "discharge_weight": discharge_weight,
            "difference": round(difference, 3),
            "difference_percent": diff_percent,
            "disputed": disputed,
            "tolerance_percent": tolerance_percent,
            "reason": reason,
        }

    @staticmethod
    def can_hedge_for_transport(transport_id: int) -> tuple[bool, str]:
        """检查运输记录是否满足创建套保计划的条件。"""
        transport = store.find("transport_tracking", transport_id)
        if not transport:
            return False, f"运输追踪记录 {transport_id} 不存在"
        if transport.get("status") == "已撤回":
            return False, "已撤回的运输记录不能创建套保"
        if transport.get("abnormal"):
            return False, "异常运输状态不满足套保条件，需先处理异常"
        return True, ""

    @staticmethod
    def estimate_transport_risk(transport: dict[str, Any]) -> dict[str, Any]:
        """评估运输途中的套保风险等级。"""
        position = transport.get("当前位置", "")
        eta = transport.get("预计到达", "")
        risk_level = "常规"
        if transport.get("abnormal"):
            risk_level = "高"
        elif "中转" in position or "锚地" in position:
            risk_level = "中"
        return {
            "transport_id": transport.get("id"),
            "risk_level": risk_level,
            "position": position,
            "eta": eta,
            "recommended_hedge_ratio": {"低": 0.3, "常规": 0.5, "中": 0.7, "高": 0.9}.get(risk_level, 0.5),
        }

    # ---- 风控链 ----

    @staticmethod
    def can_claim_for_storage(storage_id: int) -> tuple[bool, str]:
        """检查堆场记录是否满足保险理赔条件。"""
        storage = store.find("storage_record", storage_id)
        if not storage:
            return False, f"堆场记录 {storage_id} 不存在"
        if not storage.get("abnormal"):
            return False, "堆场记录未标记为异常，无法发起理赔"
        existing_claims = store.find_all_by_field("insurance_claim", "保单项号",
                                                   storage.get("堆场编号", ""))
        if any(c.get("status") not in ("已撤回",) for c in existing_claims):
            return False, "该堆场已有进行中的理赔记录"
        return True, ""

    @staticmethod
    def can_create_batch_from_tender(tender_id: int) -> tuple[bool, str]:
        """检查中标后是否满足创建批次的业务条件。"""
        tender = store.find("tender_board", tender_id)
        if not tender:
            return False, f"招标记录 {tender_id} 不存在"
        if tender.get("status") != "已确认":
            return False, f"招标记录状态为「{tender.get('status')}」，需先确认中标"
        existing_batches = store.find_all_by_field(
            "batch_receipt", "登记批号", tender.get("招标编号", ""))
        if existing_batches:
            return False, f"招标编号 {tender.get('招标编号')} 已有对应批次"
        return True, tender.get("品种需求", "")

    # ---- 发票审核与信用校验 ----

    @staticmethod
    def can_audit_invoice(settle_id: int) -> tuple[bool, str]:
        """检查结算单是否满足开票审核条件。"""
        settle = store.find("settle_calc", settle_id)
        if not settle:
            return False, f"结算单 {settle_id} 不存在"
        if settle.get("status") != "已确认":
            return False, f"结算单状态为「{settle.get('status')}」，需先确认结算"
        return True, ""

    @staticmethod
    def check_counterparty_credit(contract_id: str) -> dict[str, Any]:
        """校验交易对手的信用等级与授信额度。"""
        contract = store.find_by_field("contract_term", "合同编号", contract_id)
        if not contract:
            return {"ok": False, "reason": f"合同 {contract_id} 不存在"}
        counterparties = store.find_all_by_field("counterparty_info", "对手名称",
                                                  contract.get("品种规格", ""))
        if counterparties:
            cp = counterparties[0]
            credit = cp.get("信用等级", "未评级")
            limit = float(cp.get("授信额度", 0) or 0)
            ok = credit not in ("D级", "未评级") and limit > 0
            return {
                "ok": ok,
                "credit_level": credit,
                "credit_limit": limit,
                "counterparty": cp.get("对手名称", ""),
                "reason": "" if ok else f"信用等级{credit}或授信额度{limit}不满足交易条件",
            }
        return {"ok": False, "reason": "未找到对应交易对手信息"}

    @staticmethod
    def full_business_chain_health() -> dict[str, Any]:
        """全业务链健康状态检查。"""
        return store.business_chain_status()


def grade_level_coefficient(grade_level: str) -> float:
    """品位等级对应品位系数。"""
    return {
        "优级": 1.00, "一级": 1.00, "二级": 1.00,
        "三级": 1.00, "四级": 1.00, "等外": 1.00,
    }.get(grade_level, 1.00)


orchestrator = BusinessOrchestrator()