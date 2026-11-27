<template>
  <div class="app-shell">
    <aside class="app-side">
      <h1 class="app-title">有色金属贸易质检与结算台</h1>
      <nav class="nav-list">
        <RouterLink v-for="item in navItems" :key="item.path" :to="item.path" class="nav-item">
          {{ item.label }}
        </RouterLink>
      </nav>
    </aside>
    <main class="app-main">
      <header class="app-head">
        <span class="head-desc">采购员提交矿产品批次报检，质检员按检验项逐项录入检测结果并判定品位，结算员根据品位与合同条款核算结算金额。</span>
        <span class="head-user">当前值班：业务协作组</span>
      </header>
      <RouterView />
    </main>
  </div>
</template>

<script setup lang="ts">
const navItems = [{ label: "运营概览", path: "/" }, { label: "批次接收", path: "/batch_receipt" }, { label: "取样分样", path: "/sample_divide" }, { label: "检验项目", path: "/assay_item" }, { label: "检测结果", path: "/assay_result" }, { label: "品位判定", path: "/grade_judgment" }, { label: "合同条款", path: "/contract_term" }, { label: "计价行情", path: "/price_quotation" }, { label: "结算计算", path: "/settle_calc" }, { label: "重量争议", path: "/weight_dispute" }, { label: "复检申请", path: "/recheck_apply" }, { label: "发运计划", path: "/delivery_schedule" }, { label: "发票审核", path: "/invoice_audit" }, { label: "保险理赔", path: "/insurance_claim" }, { label: "交易对手", path: "/counterparty_info" }, { label: "堆场记录", path: "/storage_record" }, { label: "运输追踪", path: "/transport_tracking" }, { label: "套保计划", path: "/hedging_plan" }, { label: "招标看板", path: "/tender_board" }]
</script>
