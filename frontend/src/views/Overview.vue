<template>
  <section class="page">
    <header class="page-head">
      <div>
        <h2>运营概览</h2>
        <p class="page-desc">汇总各业务模块的关键指标，四条业务链端到端监控。</p>
      </div>
      <div class="page-actions">
        <button class="btn" data-testid="refresh-overview" type="button" @click="refreshAll">刷新概览</button>
      </div>
    </header>

    <div class="stat-row">
      <article v-for="card in cards" :key="card.label" class="stat-card">
        <span class="stat-label">{{ card.label }}</span>
        <strong class="stat-value">{{ card.value }}</strong>
      </article>
    </div>

    <!-- 四条业务链看板 -->
    <h3 class="section-title">业务链状态</h3>
    <div class="chain-grid">
      <article v-for="chain in businessChains" :key="chain.name" class="chain-card"
               :class="{ 'chain-alert': chain.abnormal > 0 }">
        <h4 class="chain-name">
          {{ chain.name }}
          <span v-if="chain.abnormal > 0" class="chain-badge abnormal">异常 {{ chain.abnormal }}</span>
        </h4>
        <p class="chain-desc">{{ chain.description }}</p>
        <div class="chain-modules">
          <span v-for="mod in chain.moduleDetails" :key="mod.module" class="chain-module-tag"
                :class="{ active: mod.confirmed === mod.total && mod.total > 0,
                         warning: mod.pending > 0,
                         error: mod.abnormal > 0 }">
            {{ mod.module }}
            <small>{{ mod.confirmed }}/{{ mod.total }}</small>
          </span>
        </div>
      </article>
    </div>

    <!-- 模块表格 -->
    <h3 class="section-title">模块明细</h3>
    <table class="data-table">
      <thead>
        <tr>
          <th>业务模块</th>
          <th>业务链</th>
          <th>总量</th>
          <th>待处理</th>
          <th>已确认</th>
          <th>异常量</th>
          <th>状态</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in enrichedModuleRows" :key="row.name">
          <td>{{ row.displayName }}</td>
          <td>
            <span v-if="row.chain" class="chain-tag">{{ row.chain }}</span>
            <span v-else>—</span>
          </td>
          <td>{{ row.created }}</td>
          <td>{{ row.pending }}</td>
          <td>{{ row.confirmed }}</td>
          <td>{{ row.abnormal }}</td>
          <td>
            <span v-if="row.abnormal > 0" class="status-badge error">异常</span>
            <span v-else-if="row.pending > 0" class="status-badge warning">处理中</span>
            <span v-else-if="row.confirmed > 0" class="status-badge ok">正常</span>
            <span v-else class="status-badge">空闲</span>
          </td>
        </tr>
      </tbody>
    </table>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { fetchJson } from '@/api/client'
import { BUSINESS_CHAINS, MODULE_BY_KEY } from '@/data/modules'

type Overview = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number; confirmed?: number; statuses?: string[] }[]
}

type ChainModule = {
  module: string
  total: number
  pending: number
  confirmed: number
  abnormal: number
}

const cards = ref<Overview['cards']>([])
const moduleRows = ref<Overview['modules']>([])
const chainData = ref<Record<string, { modules: Record<string, { total: number; pending: number; confirmed: number; abnormal: number }> }>>({})
const chainModuleMap = ref<Record<string, string>>({})

const enrichedModuleRows = computed(() =>
  moduleRows.value.map(row => ({
    ...row,
    displayName: MODULE_BY_KEY.get(row.name)?.name || row.name,
    chain: chainModuleMap.value[row.name] || '',
  }))
)

const businessChains = computed(() =>
  BUSINESS_CHAINS.map(chain => {
    const modules = chainData.value?.[chain.name]?.modules || {}
    const details: ChainModule[] = []
    let totalAbnormal = 0
    for (const modKey of chain.modules) {
      const mod = modules[modKey]
      if (mod) {
        details.push({ module: MODULE_BY_KEY.get(modKey)?.name || modKey, ...mod })
        totalAbnormal += mod.abnormal
      }
    }
    return {
      ...chain,
      moduleDetails: details,
      abnormal: totalAbnormal,
    }
  })
)

async function refreshAll() {
  await loadOverview()
  await loadChains()
}

async function loadOverview() {
  try {
    const payload = await fetchJson<Overview>('/api/overview')
    cards.value = payload.cards
    moduleRows.value = payload.modules
  } catch {
    cards.value = [{ "label": "业务模块", "value": 0 }, { "label": "今日新增", "value": 0 },
                   { "label": "待处理", "value": 0 }, { "label": "异常量", "value": 0 },
                   { "label": "已确认", "value": 0 }]
    moduleRows.value = []
  }
}

async function loadChains() {
  try {
    const payload = await fetchJson<Record<string, any>>('/api/business-chains')
    chainData.value = payload
    // build module->chain map
    const map: Record<string, string> = {}
    for (const chain of BUSINESS_CHAINS) {
      for (const mod of chain.modules) {
        map[mod] = chain.name
      }
    }
    chainModuleMap.value = map
  } catch {
    chainData.value = {}
  }
}

onMounted(async () => {
  await loadOverview()
  await loadChains()
})
</script>

<style scoped>
.section-title {
  margin: 24px 0 12px;
  font-size: 16px;
  font-weight: 600;
}
.chain-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 16px;
  margin-bottom: 16px;
}
.chain-card {
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 16px;
  background: #fff;
}
.chain-card.chain-alert {
  border-color: #fc8181;
}
.chain-name {
  margin: 0 0 4px;
  font-size: 15px;
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 8px;
}
.chain-desc {
  margin: 0 0 12px;
  font-size: 12px;
  color: #718096;
}
.chain-modules {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.chain-module-tag {
  padding: 3px 8px;
  border-radius: 4px;
  background: #edf2f7;
  font-size: 12px;
  display: flex;
  align-items: center;
  gap: 4px;
}
.chain-module-tag.active { background: #c6f6d5; }
.chain-module-tag.warning { background: #fefcbf; }
.chain-module-tag.error { background: #fed7d7; }
.chain-badge {
  font-size: 11px;
  padding: 2px 6px;
  border-radius: 4px;
  background: #fed7d7;
  color: #c53030;
}
.chain-tag {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 4px;
  background: #ebf4ff;
  color: #2b6cb0;
}
.status-badge {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 4px;
  background: #edf2f7;
}
.status-badge.ok { background: #c6f6d5; color: #276749; }
.status-badge.warning { background: #fefcbf; color: #975a16; }
.status-badge.error { background: #fed7d7; color: #c53030; }
</style>