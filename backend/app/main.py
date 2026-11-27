"""有色金属贸易质检与结算台 后端服务入口。

启动：uvicorn app.main:app --host 127.0.0.1 --port 8000
健康检查：GET /api/health

业务链：
  质检链：批次接收→取样分样→检验项目→检测结果→品位判定
  结算链：品位判定×合同条款×计价行情→结算计算→发票审核→交易对手
  物流链：发运计划→运输追踪→重量争议→复检申请
  风控链：堆场记录→保险理赔；运输追踪→套保计划；招标看板→批次接收
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import ROUTERS
from app.routers.business import router as business_router
from app.routers.workflow import router as workflow_router
from app.seed import SEED_ROWS
from app.store import store

app = FastAPI(title="有色金属贸易质检与结算台", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 初始化种子数据
store.init_tables(SEED_ROWS)


@app.get("/api/health")
def health() -> dict[str, object]:
    """健康检查：确认服务已经监听、示例数据已经就绪。"""
    return {
        "ok": True,
        "app": settings.app_name,
        "modules": len(store.module_names()),
        "total_entries": sum(len(store.rows(name)) for name in store.module_names()),
        "business_flows": 12,
        "business_chains": 4,
    }


@app.get("/api/overview")
def overview() -> dict[str, object]:
    """运营概览：把各业务模块的待处理量汇总成看板卡片。"""
    return store.overview()


@app.get("/api/business-chains")
def business_chains() -> dict[str, object]:
    """四条业务链端到端概览。"""
    return store.business_chain_status()


# 资源路由含 /api/{module}，必须放在固定路径之后注册
for module in ROUTERS:
    app.include_router(module.router)

# 业务编排路由
app.include_router(business_router)

# 业务流程执行路由
app.include_router(workflow_router)