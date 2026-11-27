# 有色金属贸易质检与结算台

采购员提交矿产品批次报检，质检员按检验项逐项录入检测结果并判定品位，结算员根据品位与合同条款核算结算金额。

这是一个前后端分离的管理平台：前端 Vue 3 + Vite + TypeScript，后端 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 批次接收 | `batch_receipt` | 批次单 | 矿产品种、矿源地、毛重吨数 |
| 取样分样 | `sample_divide` | 分样单 | 批次编号、取样方法、分样份数 |
| 检验项目 | `assay_item` | 检验单 | 检验编号、元素名称、检验方法 |
| 检测结果 | `assay_result` | 结果单 | 检验编号、检测数值、计量单位 |
| 品位判定 | `grade_judgment` | 判定单 | 批次编号、检验编号、品位等级 |
| 合同条款 | `contract_term` | 合同单 | 合同编号、品种规格、计价基准 |
| 计价行情 | `price_quotation` | 行情单 | 品种名称、报价日期、现货价格 |
| 结算计算 | `settle_calc` | 结算单 | 合同编号、结算干吨、计价系数 |
| 重量争议 | `weight_dispute` | 争议单 | 批次编号、装港重量、到港重量 |
| 复检申请 | `recheck_apply` | 复检单 | 原检验编号、争议批次、复检方法 |
| 发运计划 | `delivery_schedule` | 发运单 | 装港地点、卸港地点、计划船期 |
| 发票审核 | `invoice_audit` | 发票单 | 结算编号、发票金额、税额 |
| 保险理赔 | `insurance_claim` | 理赔单 | 保单项号、出险原因、估损金额 |
| 交易对手 | `counterparty_info` | 对手单 | 对手名称、信用等级、授信额度 |
| 堆场记录 | `storage_record` | 堆场单 | 堆场编号、存放区域、入库时刻 |
| 运输追踪 | `transport_tracking` | 追踪单 | 船名航次、当前位置、预计到达 |
| 套保计划 | `hedging_plan` | 套保单 | 品种名称、套保方向、套保数量 |
| 招标看板 | `tender_board` | 招标单 | 招标编号、品种需求、数量区间 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 每个模块仍保留独立`backend/app/services/<模块>.py`；纯前端保留
  `frontend/src/domain/<模块>.ts`，用于承载真实业务差异并维持36题位容量。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

领域：其它垂类行业
子方向：其他
