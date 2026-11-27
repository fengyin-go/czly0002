"""内存数据仓库：给每个业务模块准备一份可筛选、可流转的示例数据。

真实项目里这里会换成数据库访问层；当前实现只依赖标准库，保证克隆下来就能起。
v2 增强：跨模块查询、关联写入、聚合统计。
"""
from __future__ import annotations

from typing import Any


class Store:
    def __init__(self) -> None:
        self._tables: dict[str, list[dict[str, Any]]] = {}

    def init_tables(self, seed: dict[str, list[dict[str, Any]]]) -> None:
        self._tables = {
            name: [dict(row) for row in rows] for name, rows in seed.items()
        }

    def module_names(self) -> list[str]:
        return sorted(self._tables)

    def rows(self, module: str) -> list[dict[str, Any]]:
        return self._tables.setdefault(module, [])

    def find(self, module: str, entry_id: int) -> dict[str, Any] | None:
        for row in self.rows(module):
            if int(row.get("id", 0)) == entry_id:
                return row
        return None

    def find_by_field(self, module: str, field: str, value: Any) -> dict[str, Any] | None:
        """按任意字段查找一条记录。"""
        for row in self.rows(module):
            if str(row.get(field, "")) == str(value):
                return row
        return None

    def find_all_by_field(self, module: str, field: str, value: Any) -> list[dict[str, Any]]:
        """按任意字段查找所有匹配记录。"""
        return [row for row in self.rows(module) if str(row.get(field, "")) == str(value)]

    def count_by_status(self, module: str, status: str) -> int:
        """按状态统计记录数。"""
        return sum(1 for row in self.rows(module) if row.get("status") == status)

    def count_by_field(self, module: str, field: str, value: Any) -> int:
        """按字段值统计记录数。"""
        return sum(1 for row in self.rows(module) if str(row.get(field, "")) == str(value))

    def cross_module_matches(self, source_module: str, source_field: str,
                              target_module: str, target_field: str) -> list[dict[str, Any]]:
        """跨模块匹配：返回目标模块中与源模块字段匹配的记录。"""
        source_values = {
            row.get(source_field) for row in self.rows(source_module) if row.get(source_field)
        }
        return [
            row for row in self.rows(target_module)
            if row.get(target_field) in source_values
        ]

    def overview(self) -> dict[str, object]:
        modules: list[dict[str, object]] = []
        for name in self.module_names():
            rows = self.rows(name)
            statuses = set(row.get("status", "") for row in rows)
            modules.append({
                "name": name,
                "created": len(rows),
                "pending": sum(1 for row in rows if row.get("pending")),
                "abnormal": sum(1 for row in rows if row.get("abnormal")),
                "statuses": sorted(statuses),
                "confirmed": sum(1 for row in rows if row.get("status") == "已确认"),
                "draft": sum(1 for row in rows if row.get("status") == "草稿"),
            })
        cards = [
            {"label": "业务模块", "value": len(modules)},
            {"label": "今日新增", "value": sum(int(item["created"]) for item in modules)},
            {"label": "待处理", "value": sum(int(item["pending"]) for item in modules)},
            {"label": "异常量", "value": sum(int(item["abnormal"]) for item in modules)},
            {"label": "已确认", "value": sum(int(item["confirmed"]) for item in modules)},
        ]
        return {"cards": cards, "modules": modules}

    def business_chain_status(self) -> dict[str, Any]:
        """返回核心业务链的端到端状态统计。"""
        chains = {
            "质检链": {
                "modules": ["batch_receipt", "sample_divide", "assay_item",
                           "assay_result", "grade_judgment"],
                "description": "批次接收→取样分样→检验项目→检测结果→品位判定",
            },
            "结算链": {
                "modules": ["contract_term", "price_quotation", "settle_calc",
                           "invoice_audit", "counterparty_info"],
                "description": "合同条款×计价行情→结算计算→发票审核→交易对手",
            },
            "物流链": {
                "modules": ["delivery_schedule", "transport_tracking", "weight_dispute",
                           "recheck_apply"],
                "description": "发运计划→运输追踪→重量争议→复检申请",
            },
            "风控链": {
                "modules": ["storage_record", "insurance_claim", "hedging_plan", "tender_board"],
                "description": "堆场记录→保险理赔；运输追踪→套保计划；招标看板→批次接收",
            },
        }
        result = {}
        for chain_name, chain_info in chains.items():
            chain_data = {"description": chain_info["description"], "modules": {}}
            for mod in chain_info["modules"]:
                rows = self.rows(mod)
                chain_data["modules"][mod] = {
                    "total": len(rows),
                    "pending": sum(1 for r in rows if r.get("pending")),
                    "confirmed": sum(1 for r in rows if r.get("status") == "已确认"),
                    "abnormal": sum(1 for r in rows if r.get("abnormal")),
                }
            result[chain_name] = chain_data
        return result


store = Store()