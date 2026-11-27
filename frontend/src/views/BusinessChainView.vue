<template>
  <section class="page">
    <header class="page-head">
      <div>
        <h2>业务流程看板</h2>
        <p class="page-desc">12 条跨模块业务流程端到端查看与执行。</p>
      </div>
      <div class="page-actions">
        <button class="btn primary" type="button" @click="refreshAll">刷新全部</button>
      </div>
    </header>

    <div v-if="chains.length === 0" class="empty-state">流程数据加载中...</div>

    <article v-for="chain in chains" :key="chain.name" class="chain-section">
      <h3 class="chain-title">
        {{ chain.name }}
        <span v-if="chain.status === 'ok'" class="badge ok">正常</span>
        <span v-else-if="chain.status === 'warning'" class="badge warn">需关注</span>
        <span v-else class="badge">检查中</span>
      </h3>
      <div class="flow-steps">
        <template v-for="(step, idx) in chain.steps" :key="step.name">
          <div class="flow-node" :class="step.statusClass">
            <div class="node-header">{{ step.name }}</div>
            <div class="node-metrics">
              <span>总 {{ step.total }}</span>
              <span>待 {{ step.pending }}</span>
              <span>确 {{ step.confirmed }}</span>
              <span v-if="step.abnormal > 0" class="metric-abnormal">异 {{ step.abnormal }}</span>
            </div>
          </div>
          <div v-if="idx < chain.steps.length - 1" class="flow-arrow" :class="stepConnector(step, chain.steps[idx + 1])">
            →
          </div>
        </template>
      </div>
      <div class="chain-info">
        <div class="chain-dependency" v-if="chain.dependencies">
          <strong>关键依赖：</strong>{{ chain.dependencies }}
        </div>
        <div class="chain-actions">
          <button class="btn small" v-for="action in chain.quickActions" :key="action.label"
                  :disabled="action.disabled" @click="executeAction(chain.name, action.endpoint, action.params)">
            {{ action.label }}
          </button>
        </div>
      </div>
    </article>

    <div v-if="executionResult" class="execution-panel">
      <h3>执行结果</h3>
      <pre class="execution-output">{{ executionResult }}</pre>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { fetchJson } from '@/api/client'
import { BUSINESS_CHAINS, MODULE_BY_KEY } from '@/data/modules'

type ChainStep = {
  name: string; moduleKey: string; total: number; pending: number;
  confirmed: number; abnormal: number; statusClass: string;
}

type ChainView = {
  name: string; description: string; status: string;
  steps: ChainStep[]; dependencies: string;
  quickActions: { label: string; endpoint: string; params: Record<string, any>; disabled: boolean }[];
}

const chains = ref<ChainView[]>([])
const executionResult = ref('')

function getStatusClass(total: number, confirmed: number, pending: number, abnormal: number): string {
  if (abnormal > 0) return 'node-error'
  if (pending > 0) return 'node-warning'
  if (confirmed === total && total > 0) return 'node-ok'
  return 'node-idle'
}

function stepConnector(current: ChainStep, next: ChainStep): string {
  if (current.abnormal > 0 || next.abnormal > 0) return 'arrow-error'
  return 'arrow-normal'
}

async function executeAction(chainName: string, endpoint: string, params: Record<string, any>) {
  executionResult.value = `执行中: ${chainName} - ${endpoint}\n`
  try {
    const res = await fetchJson<any>(`/api/workflow/${endpoint}`, {
      method: 'POST',
      body: JSON.stringify(params),
    })
    executionResult.value = JSON.stringify(res, null, 2)
  } catch (e: any) {
    executionResult.value = `失败: ${e.message || e}`
  }
}

function buildChainViews(chainData: Record<string, any>): ChainView[] {
  return BUSINESS_CHAINS.map(chainDef => {
    const modules = chainData?.[chainDef.name]?.modules || {}
    const steps: ChainStep[] = chainDef.modules.map(modKey => {
      const mod = modules[modKey] || { total: 0, pending: 0, confirmed: 0, abnormal: 0 }
      return {
        name: MODULE_BY_KEY.get(modKey)?.name || modKey,
        moduleKey: modKey, ...mod,
        statusClass: getStatusClass(mod.total, mod.confirmed, mod.pending, mod.abnormal),
      }
    })
    const hasAbnormal = steps.some(s => s.abnormal > 0)
    const hasPending = steps.some(s => s.pending > 0)
    const status = hasAbnormal ? 'warning' : hasPending ? 'warning' : 'ok'
    const dependencies = chainDef.modules.slice(1).map((m, i) =>
      `${MODULE_BY_KEY.get(chainDef.modules[i])?.name}→${MODULE_BY_KEY.get(m)?.name}`
    ).join('，')
    const quickActions = getQuickActions(chainDef.name, steps)
    return { name: chainDef.name, description: chainDef.description, status, steps, dependencies, quickActions }
  })
}

function getQuickActions(chainName: string, steps: ChainStep[]): ChainView['quickActions'] {
  const actions: Record<string, ChainView['quickActions']> = {
    '质检链': [
      { label: '检查分样就绪', endpoint: 'quality/batch-to-sample', disabled: false,
        params: { batch_id: 'BATCH-2026-001', sample_values: { 取样方法: '分层取样法', 分样份数: '4', 取样人员: '系统' } } },
    ],
    '结算链': [
      { label: '执行结算计算', endpoint: 'settlement/grade-to-settle', disabled: false,
        params: { grade_entry: { 品位等级: '二级' }, contract_id: 'CONT-CU-2026-001', spot_price: 68500, dry_ton: 17500 } },
    ],
    '物流链': [
      { label: '比对装港到港重量', endpoint: 'logistics/transport-to-dispute', disabled: false,
        params: { transport_id: 1, weight_values: { 装港重量: '18500', 到港重量: '18460', 允许偏差: '0.5' } } },
    ],
    '风控链': [
      { label: '招标到批次', endpoint: 'risk/tender-to-batch', disabled: false,
        params: { tender_id: 1, batch_values: { 矿源地: '智利', 毛重吨数: '20000', 接收人员: '系统' } } },
    ],
  }
  return actions[chainName] || []
}

async function refreshAll() {
  try {
    const payload = await fetchJson<Record<string, any>>('/api/business-chains')
    chains.value = buildChainViews(payload)
  } catch {
    chains.value = []
  }
}

onMounted(refreshAll)
</script>

<style scoped>
.chain-section {
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 20px;
  margin-bottom: 20px;
  background: #fff;
}
.chain-title {
  margin: 0 0 16px;
  font-size: 17px;
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 10px;
}
.flow-steps {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  flex-wrap: wrap;
}
.flow-node {
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  padding: 10px 14px;
  min-width: 110px;
  text-align: center;
  background: #f7fafc;
}
.flow-node.node-ok { background: #c6f6d5; border-color: #68d391; }
.flow-node.node-warning { background: #fefcbf; border-color: #f6e05e; }
.flow-node.node-error { background: #fed7d7; border-color: #fc8181; }
.flow-node.node-idle { background: #edf2f7; border-color: #cbd5e0; }
.node-header { font-size: 13px; font-weight: 600; margin-bottom: 4px; }
.node-metrics { font-size: 11px; color: #718096; display: flex; gap: 4px; flex-wrap: wrap; }
.metric-abnormal { color: #e53e3e; font-weight: 600; }
.flow-arrow { font-size: 20px; color: #a0aec0; padding-top: 8px; }
.flow-arrow.arrow-error { color: #e53e3e; }
.chain-info { margin-top: 14px; font-size: 13px; }
.chain-dependency { color: #718096; margin-bottom: 6px; }
.chain-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.execution-panel { margin-top: 24px; padding: 16px; border: 1px solid #e2e8f0; border-radius: 8px; }
.execution-output { white-space: pre-wrap; font-size: 12px; background: #f7fafc; padding: 12px; border-radius: 4px; max-height: 300px; overflow: auto; }
.badge { font-size: 11px; padding: 2px 8px; border-radius: 4px; background: #edf2f7; }
.badge.ok { background: #c6f6d5; color: #276749; }
.badge.warn { background: #fefcbf; color: #975a16; }
.btn.small { padding: 4px 12px; font-size: 12px; }
</style>