<template>
  <div class="result-display card">
    <!-- 加载状态 -->
    <div v-if="loading" class="loading-indicator">
      <div class="spinner"></div>
      <span>{{ thinking || '正在分析...' }}</span>
    </div>

    <!-- 错误信息 -->
    <div v-if="result.error" class="error-message">
      <strong>错误：</strong>{{ result.error }}
    </div>

    <!-- 意图标签 -->
    <div v-if="result.intent && !result.error" class="intent-section">
      <span :class="['intent-badge', `intent-${result.intent}`]">
        {{ intentLabel }}
      </span>
    </div>

    <!-- SQL 展示 -->
    <div v-if="result.sql" class="sql-section">
      <h3>生成的 SQL</h3>
      <pre class="sql-display">{{ result.sql }}</pre>
    </div>

    <!-- 内容块列表（新版） -->
    <div v-if="result.contentBlocks && result.contentBlocks.length" class="content-blocks-section">
      <ContentBlock 
        v-for="(block, index) in result.contentBlocks" 
        :key="index" 
        :block="block" 
      />
    </div>

    <!-- 兼容旧版数据展示 -->
    <!-- 数据表格 -->
    <div v-if="result.data && result.data.length && !result.contentBlocks" class="data-section">
      <h3>查询结果 ({{ result.data.length }} 条记录)</h3>
      <div class="table-wrapper">
        <table class="data-table">
          <thead>
            <tr>
              <th v-for="key in Object.keys(result.data[0])" :key="key">
                {{ key }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, index) in result.data" :key="index">
              <td v-for="key in Object.keys(row)" :key="key">
                {{ formatValue(row[key]) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 分析结论（兼容旧版） -->
    <div v-if="result.analysis && !result.contentBlocks" class="analysis-section">
      <h3>分析结论</h3>
      <div class="answer-text">{{ result.analysis }}</div>
    </div>

    <!-- 报告内容（兼容旧版） -->
    <div v-if="result.report && !result.contentBlocks" class="report-section">
      <h3 v-if="result.reportTitle">{{ result.reportTitle }}</h3>
      <div class="report-content" v-html="renderedReport"></div>
    </div>

    <!-- 最终回答（兼容旧版） -->
    <div v-if="result.answer && !result.report && !result.contentBlocks" class="answer-section">
      <h3>回答</h3>
      <div class="answer-text" style="white-space: pre-wrap;">{{ result.answer }}</div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { marked } from 'marked'
import ContentBlock from './ContentBlock.vue'

const props = defineProps({
  result: {
    type: Object,
    default: () => ({})
  },
  loading: {
    type: Boolean,
    default: false
  },
  thinking: {
    type: String,
    default: ''
  }
})

// 意图标签
const intentLabel = computed(() => {
  const labels = {
    query: '数据查询',
    attribution: '归因分析',
    report: '报告生成',
    unknown: '未知意图'
  }
  return labels[props.result.intent] || props.result.intent
})

// 渲染 Markdown 报告
const renderedReport = computed(() => {
  if (!props.result.report) return ''
  return marked(props.result.report)
})

// 格式化值
function formatValue(value) {
  if (value === null || value === undefined) return '-'
  if (typeof value === 'number') {
    return value.toLocaleString('zh-CN', { 
      minimumFractionDigits: 0,
      maximumFractionDigits: 2 
    })
  }
  return value
}
</script>

<style scoped>
.result-display {
  animation: fadeIn 0.3s ease;
}

@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.intent-section {
  margin-bottom: 16px;
}

.sql-section h3,
.data-section h3,
.analysis-section h3,
.report-section h3,
.answer-section h3 {
  font-size: 1rem;
  color: var(--text-secondary);
  margin-bottom: 12px;
}

.table-wrapper {
  overflow-x: auto;
}

.report-content {
  background: var(--bg-color);
  padding: 20px;
  border-radius: 8px;
}

.report-content :deep(h1) {
  font-size: 1.5rem;
  margin-bottom: 16px;
  padding-bottom: 8px;
  border-bottom: 2px solid var(--border-color);
}

.report-content :deep(h2) {
  font-size: 1.25rem;
  margin: 24px 0 12px;
  color: var(--primary-color);
}

.report-content :deep(h3) {
  font-size: 1.1rem;
  margin: 16px 0 8px;
}

.report-content :deep(ul),
.report-content :deep(ol) {
  margin-left: 24px;
  margin-bottom: 12px;
}

.report-content :deep(li) {
  margin-bottom: 4px;
}

.report-content :deep(p) {
  margin-bottom: 12px;
}

.report-content :deep(table) {
  width: 100%;
  border-collapse: collapse;
  margin: 16px 0;
}

.report-content :deep(th),
.report-content :deep(td) {
  padding: 8px 12px;
  border: 1px solid var(--border-color);
  text-align: left;
}

.report-content :deep(th) {
  background: var(--bg-color);
}
</style>
