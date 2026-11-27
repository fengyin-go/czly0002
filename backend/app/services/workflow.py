"""业务流程执行器：封装 12 条跨模块流程的端到端执行逻辑。

每个流程方法串联依赖模块的状态检查、数据验证和副作用传播，
返回完整的执行链状态供前端展示和排查。
"""
from __future__ import annotations

from typing import Any

from app.services import SERVICES, BUSINESS
from app.services.base import PostActionResult
from app.store import store


class WorkflowExecutor:
    """业务流程执行器：串联多条跨模块动作。"""

    # ===== 1. 批次接收→取样分样流程 =====

    @staticmethod
    def batch_receipt_to_sample_divide(batch_id: str, sample_values: dict[str, Any]) -> dict[str, Any]:
        """
        批次确认接收后触发取样分样：
        1. 检查批次是否已确认
        2. 检查取样分样是否已有记录（去重）
        3. 创建取样分样单
        4. 返回分样信息和下游可执行动作
        """
        steps = []
        ok, msg = BUSINESS.can_sample_divide(batch_id)
        if not ok:
            return {"success": False, "message": msg, "steps": steps}

        batch = store.find_by_field("batch_receipt", "登记批号", batch_id)
        steps.append({"stage": "batch_check", "ok": True, "detail": f"批次{batch_id}已确认"})

        # 检查是否已有分样记录
        existing = store.find_all_by_field("sample_divide", "批次编号", batch_id)
        if existing and any(s.get("status") == "已确认" for s in existing):
            steps.append({"stage": "duplicate_check", "ok": True, "detail": "已存在分样记录"})
            return {"success": True, "message": "已有分样记录", "existing_samples": existing, "steps": steps}

        # 创建分样单
        sample_service = SERVICES["sample_divide"]
        sample_values["批次编号"] = batch_id
        entry, missing = sample_service.create_entry(sample_values)
        if missing:
            return {"success": False, "message": f"缺少必填字段：{'、'.join(missing)}", "steps": steps}

        steps.append({"stage": "sample_created", "ok": True, "detail": f"分样单已创建(ID={entry['id']})"})
        return {
            "success": True,
            "message": f"已为批次{batch_id}创建分样单",
            "sample_entry": entry,
            "batch_info": {k: v for k, v in batch.items()
                          if k in ("矿产品种", "矿源地", "毛重吨数", "装港")},
            "steps": steps,
            "next_actions": [
                {"module": "sample_divide", "action": "确认分样", "entry_id": entry["id"]},
            ],
        }

    # ===== 2. 取样分样→检测结果流程 =====

    @staticmethod
    def sample_to_assay_result(assay_item_id: int, result_values: dict[str, Any]) -> dict[str, Any]:
        """
        检验项目确认后录入检测数值：
        1. 检查检验项目是否已确认
        2. 检查是否已有检测结果
        3. 创建检测结果
        """
        steps = []
        item = store.find("assay_item", assay_item_id)
        if not item:
            return {"success": False, "message": f"检验项目{assay_item_id}不存在", "steps": steps}

        if item.get("status") != "已确认":
            return {"success": False, "message": f"检验项目{assay_item_id}尚未确认", "steps": steps}
        steps.append({"stage": "assay_item_check", "ok": True,
                      "detail": f"检验项目{item.get('检验编号')}已确认"})

        # 创建检测结果
        result_service = SERVICES["assay_result"]
        result_values["检验编号"] = item.get("检验编号")
        entry, missing = result_service.create_entry(result_values)
        if missing:
            return {"success": False, "message": f"缺少必填字段：{'、'.join(missing)}", "steps": steps}

        steps.append({"stage": "result_created", "ok": True,
                      "detail": f"检测结果已创建(ID={entry['id']})"})
        return {
            "success": True,
            "message": f"已为检验项目{item.get('检验编号')}录入检测数值",
            "result_entry": entry,
            "assay_item_info": {
                "检验编号": item.get("检验编号"),
                "元素名称": item.get("元素名称"),
                "检验方法": item.get("检验方法"),
                "参考标准": item.get("参考标准"),
            },
            "steps": steps,
        }

    # ===== 3. 检测结果→品位判定流程 =====

    @staticmethod
    def assay_result_to_grade_judgment(assay_result_id: int) -> dict[str, Any]:
        """
        检测结果确认后进行品位判定：
        1. 检查检测结果是否已确认
        2. 查询关联的检验项目获取元素信息
        3. 自动计算品位等级
        4. 返回判定结果
        """
        steps = []
        result = store.find("assay_result", assay_result_id)
        if not result:
            return {"success": False, "message": f"检测结果{assay_result_id}不存在", "steps": steps}

        if result.get("status") != "已确认":
            return {"success": False, "message": f"检测结果{assay_result_id}尚未确认", "steps": steps}
        steps.append({"stage": "result_check", "ok": True,
                      "detail": f"检测结果{assay_result_id}已确认"})

        # 获取关联的检验项目
        item = store.find_by_field("assay_item", "检验编号", result.get("检验编号", ""))
        if not item:
            return {"success": False, "message": "未找到关联的检验项目", "steps": steps}

        element = item.get("元素名称", "铜")
        try:
            value = float(result.get("检测数值", 0))
        except (ValueError, TypeError):
            return {"success": False, "message": "检测数值无效", "steps": steps}

        # 自动判定品位
        grade_result = BUSINESS.calculate_grade(value, element)
        steps.append({"stage": "grade_calculated", "ok": True,
                      "detail": f"品位判定：{grade_result.get('judgment')}"})

        return {
            "success": True,
            "message": f"{element}含量{value}%判定为{grade_result.get('grade_level')}",
            "grade_result": grade_result,
            "assay_info": {
                "assay_id": item.get("检验编号"),
                "element": element,
                "measured_value": value,
                "unit": result.get("计量单位", "%"),
                "standard": item.get("参考标准", ""),
            },
            "steps": steps,
            "next_actions": [
                {"module": "grade_judgment", "action": "确认判定",
                 "suggested_values": {
                     "批次编号": item.get("批次关联", ""),
                     "检验编号": item.get("检验编号", ""),
                     "品位等级": grade_result.get("grade_level", ""),
                     "判定基准": item.get("参考标准", "GB/T4699"),
                     "元素名称": element,
                     "测定数值": str(value),
                 }},
            ],
        }

    # ===== 4. 品位判定→结算计算流程 =====

    @staticmethod
    def grade_to_settlement(grade_entry: dict[str, Any], contract_id: str,
                            spot_price: float, dry_ton: float) -> dict[str, Any]:
        """
        品位判定确认后执行结算计算：
        1. 验证合同状态
        2. 获取成分系数
        3. 执行结算计算
        4. 返回结算结果和建议的建单参数
        """
        steps = []
        contract = store.find_by_field("contract_term", "合同编号", contract_id)
        if not contract:
            return {"success": False, "message": f"合同{contract_id}不存在", "steps": steps}
        if contract.get("status") != "已确认":
            return {"success": False, "message": f"合同{contract_id}尚未确认", "steps": steps}
        steps.append({"stage": "contract_check", "ok": True, "detail": f"合同{contract_id}已确认"})

        grade_level = grade_entry.get("品位等级", "三级")
        price_coefficient = BUSINESS.get_price_coefficient(grade_level, spot_price)
        steps.append({"stage": "coefficient_calc", "ok": True,
                      "detail": f"计价系数：{price_coefficient}（品位{grade_level}，现货{spot_price}）"})

        settlement = BUSINESS.calculate_settle_amount(grade_level, spot_price, dry_ton, price_coefficient)
        steps.append({"stage": "settlement_calc", "ok": True,
                      "detail": f"结算金额：{settlement['settle_amount']}元"})

        return {
            "success": True,
            "message": f"结算金额：{settlement['settle_amount']}元",
            "settlement": settlement,
            "contract_info": {
                "合同编号": contract.get("合同编号"),
                "品种规格": contract.get("品种规格"),
                "计价基准": contract.get("计价基准"),
                "数量吨数": contract.get("数量吨数"),
            },
            "steps": steps,
        }

    # ===== 5. 结算计算→发票审核流程 =====

    @staticmethod
    def settlement_to_invoice(settle_id: int, invoice_values: dict[str, Any]) -> dict[str, Any]:
        """
        结算确认后开票审核：
        1. 校验结算金额与发票金额
        2. 创建发票记录
        """
        steps = []
        settle = store.find("settle_calc", settle_id)
        if not settle:
            return {"success": False, "message": f"结算单{settle_id}不存在", "steps": steps}
        if settle.get("status") != "已确认":
            return {"success": False, "message": f"结算单{settle_id}尚未确认", "steps": steps}
        steps.append({"stage": "settle_check", "ok": True, "detail": f"结算单{settle_id}已确认"})

        # 金额校验
        try:
            invoice_amount = float(invoice_values.get("发票金额", 0))
            settle_amount = float(settle.get("结算金额", 0))
        except (ValueError, TypeError):
            return {"success": False, "message": "金额格式无效", "steps": steps}

        tolerance = max(settle_amount * 0.01, 10)
        if abs(invoice_amount - settle_amount) > tolerance:
            steps.append({"stage": "amount_check", "ok": False,
                          "detail": f"发票金额{invoice_amount}与结算金额{settle_amount}偏差超标"})
            return {"success": False,
                    "message": f"发票金额{invoice_amount}与结算金额{settle_amount}偏差过大",
                    "steps": steps}
        steps.append({"stage": "amount_check", "ok": True, "detail": "发票金额与结算金额一致"})

        invoice_service = SERVICES["invoice_audit"]
        invoice_values["结算编号"] = settle.get("合同编号", "")
        entry, missing = invoice_service.create_entry(invoice_values)
        if missing:
            return {"success": False, "message": f"缺少必填字段：{'、'.join(missing)}", "steps": steps}

        steps.append({"stage": "invoice_created", "ok": True,
                      "detail": f"发票已创建(ID={entry['id']})"})
        return {
            "success": True,
            "message": f"已为结算单{settle_id}开票",
            "invoice_entry": entry,
            "steps": steps,
        }

    # ===== 6. 发票审核→交易对手信用校验流程 =====

    @staticmethod
    def invoice_to_counterparty_check(contract_id: str) -> dict[str, Any]:
        """发票审核后校验交易对手信用等级和授信额度。"""
        return BUSINESS.check_counterparty_credit(contract_id)

    # ===== 7. 发运计划→运输追踪流程 =====

    @staticmethod
    def schedule_to_transport(schedule_id: int, transport_values: dict[str, Any]) -> dict[str, Any]:
        """发运计划确认后创建运输追踪记录。"""
        steps = []
        schedule = store.find("delivery_schedule", schedule_id)
        if not schedule:
            return {"success": False, "message": f"发运计划{schedule_id}不存在", "steps": steps}
        if schedule.get("status") != "已确认":
            return {"success": False, "message": f"发运计划{schedule_id}尚未确认", "steps": steps}
        steps.append({"stage": "schedule_check", "ok": True, "detail": "发运计划已确认"})

        transport_service = SERVICES["transport_tracking"]
        transport_values["登记批号"] = schedule.get("登记批号", "")
        entry, missing = transport_service.create_entry(transport_values)
        if missing:
            return {"success": False, "message": f"缺少必填字段：{'、'.join(missing)}", "steps": steps}

        return {"success": True, "message": "运输追踪记录已创建", "transport_entry": entry, "steps": steps}

    # ===== 8. 运输追踪→重量争议流程 =====

    @staticmethod
    def transport_to_weight_dispute(transport_id: int, weight_values: dict[str, Any]) -> dict[str, Any]:
        """运输到港后创建装港到港重量比对。"""
        steps = []
        try:
            load_w = float(weight_values.get("装港重量", 0))
            dis_w = float(weight_values.get("到港重量", 0))
            tolerance = float(weight_values.get("允许偏差", 0.5))
        except (ValueError, TypeError):
            return {"success": False, "message": "重量参数无效", "steps": steps}

        comparison = BUSINESS.compare_weight(load_w, dis_w, tolerance)
        steps.append({"stage": "compare", "ok": True,
                      "detail": f"差异{comparison['difference_percent']}%，"
                               f"{'触发争议' if comparison['disputed'] else '在允许范围内'}"})

        return {
            "success": True,
            "message": comparison.get("reason", "重量比对完成"),
            "comparison": comparison,
            "steps": steps,
            "next_actions": [
                {"module": "weight_dispute", "action": "确认争议",
                 "suggested_values": weight_values},
            ] if comparison.get("disputed") else [],
        }

    # ===== 9. 重量争议→复检申请流程 =====

    @staticmethod
    def dispute_to_recheck(batch_id: str, recheck_values: dict[str, Any]) -> dict[str, Any]:
        """重量争议确认后发起复检申请。"""
        steps = []
        disputes = store.find_all_by_field("weight_dispute", "批次编号", batch_id)
        confirmed = [d for d in disputes if d.get("status") == "已确认"]
        if not confirmed:
            return {"success": False, "message": f"批次{batch_id}没有已确认的争议记录", "steps": steps}
        steps.append({"stage": "dispute_check", "ok": True,
                      "detail": f"找到{len(confirmed)}条已确认争议"})

        recheck_service = SERVICES["recheck_apply"]
        recheck_values["争议批次"] = batch_id
        entry, missing = recheck_service.create_entry(recheck_values)
        if missing:
            return {"success": False, "message": f"缺少必填字段：{'、'.join(missing)}", "steps": steps}

        return {"success": True, "message": "复检申请已创建", "recheck_entry": entry, "steps": steps}

    # ===== 10. 堆场异常→保险理赔流程 =====

    @staticmethod
    def storage_incident_to_claim(storage_id: int, claim_values: dict[str, Any]) -> dict[str, Any]:
        """堆场标记异常后触发保险理赔。"""
        steps = []
        ok, msg = BUSINESS.can_claim_for_storage(storage_id)
        if not ok:
            return {"success": False, "message": msg, "steps": steps}
        steps.append({"stage": "storage_check", "ok": True, "detail": "堆场异常确认"})

        storage = store.find("storage_record", storage_id)
        claim_service = SERVICES["insurance_claim"]
        claim_values["保单项号"] = storage.get("堆场编号", "")
        entry, missing = claim_service.create_entry(claim_values)
        if missing:
            return {"success": False, "message": f"缺少必填字段：{'、'.join(missing)}", "steps": steps}

        return {"success": True, "message": "理赔报案已创建", "claim_entry": entry,
                "storage_info": {"堆场编号": storage.get("堆场编号"),
                                "总吨数": storage.get("总吨数"),
                                "品种清单": storage.get("品种清单")},
                "steps": steps}

    # ===== 11. 运输异常→套保计划流程 =====

    @staticmethod
    def transport_risk_to_hedging(transport_id: int, hedge_values: dict[str, Any]) -> dict[str, Any]:
        """运输追踪异常后创建/调整套保计划。"""
        steps = []
        transport = store.find("transport_tracking", transport_id)
        if not transport:
            return {"success": False, "message": f"运输记录{transport_id}不存在", "steps": steps}

        risk = BUSINESS.estimate_transport_risk(transport)
        steps.append({"stage": "risk_assessment", "ok": True,
                      "detail": f"风险等级：{risk['risk_level']}，建议套保比例：{risk['recommended_hedge_ratio']}"})

        hedge_service = SERVICES["hedging_plan"]
        entry, missing = hedge_service.create_entry(hedge_values)
        if missing:
            return {"success": False, "message": f"缺少必填字段：{'、'.join(missing)}", "steps": steps}

        return {"success": True, "message": f"套保计划已创建(ID={entry['id']})",
                "hedge_entry": entry, "risk_assessment": risk, "steps": steps}

    # ===== 12. 招标中标→批次接收流程 =====

    @staticmethod
    def tender_to_batch(tender_id: int, batch_values: dict[str, Any]) -> dict[str, Any]:
        """招标确认中标后创建批次接收记录。"""
        steps = []
        ok, commodity = BUSINESS.can_create_batch_from_tender(tender_id)
        if not ok:
            return {"success": False, "message": commodity if isinstance(commodity, str) else "",
                    "steps": steps}
        steps.append({"stage": "tender_check", "ok": True,
                      "detail": f"招标已确认中标"})

        tender = store.find("tender_board", tender_id)
        batch_service = SERVICES["batch_receipt"]
        batch_values["矿产品种"] = commodity or tender.get("品种需求", "")
        batch_values["合同关联"] = tender.get("招标编号", "")
        entry, missing = batch_service.create_entry(batch_values)
        if missing:
            return {"success": False, "message": f"缺少必填字段：{'、'.join(missing)}", "steps": steps}

        return {"success": True, "message": "批次接收记录已创建", "batch_entry": entry,
                "tender_info": {"招标编号": tender.get("招标编号"),
                               "品种需求": tender.get("品种需求"),
                               "数量区间": tender.get("数量区间")},
                "steps": steps}

    # ===== 全流程健康检查 =====

    @staticmethod
    def execute_full_quality_chain(batch_id: str) -> dict[str, Any]:
        """执行完整质检链：批次→分样→检验→检测→判定。"""
        results = {}
        # Step 1: 批次→分样
        sample_result = WorkflowExecutor.batch_receipt_to_sample_divide(
            batch_id, {"取样方法": "分层取样法", "分样份数": "4", "取样人员": "系统"})
        results["sample"] = sample_result

        # Step 2: 分样→检验项目（检查已有项目）
        items = store.find_all_by_field("assay_item", "批次关联", batch_id)
        if items:
            # Step 3: 检验项目→检测结果
            for item in items:
                if item.get("status") == "已确认":
                    result = WorkflowExecutor.sample_to_assay_result(
                        item["id"], {"检测数值": "25.0", "计量单位": "%", "检测人员": "系统"})
                    results[f"assay_result_{item['id']}"] = result
                    if result["success"] and result.get("result_entry"):
                        # Step 4: 检测→判定
                        grade_result = WorkflowExecutor.assay_result_to_grade_judgment(
                            result["result_entry"]["id"])
                        results[f"grade_{item['id']}"] = grade_result

        return {"chain": "质检链", "batch_id": batch_id, "results": results}


executor = WorkflowExecutor()