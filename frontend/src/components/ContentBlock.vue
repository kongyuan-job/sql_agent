<template>
  <div class="content-block" :class="`content-block-${block.type}`">
    <!-- 文本类型 -->
    <div v-if="block.type === 'text'" class="text-block">
      <h4 v-if="block.metadata?.title" class="block-title">{{ block.metadata.title }}</h4>
      <div class="text-content" style="white-space: pre-wrap;">{{ block.data }}</div>
    </div>

    <!-- 表格类型 -->
    <div v-else-if="block.type === 'table'" class="table-block">
      <h4 v-if="block.metadata?.title" class="block-title">{{ block.metadata.title }}</h4>
      <p v-if="block.metadata?.summary" class="block-summary">{{ block.metadata.summary }}</p>
      <div class="table-wrapper">
        <table class="data-table">
          <thead>
            <tr>
              <th v-for="col in block.data.columns" :key="col.key" :style="getColStyle(col)">
                {{ col.label }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, index) in block.data.rows" :key="index" :class="{ 'stripe-row': index % 2 === 1 }">
              <td v-for="col in block.data.columns" :key="col.key" :style="getColStyle(col)">
                <span v-if="col.format === 'currency'" class="currency-value">
                  {{ formatCurrency(row[col.key]) }}
                </span>
                <span v-else-if="col.format === 'percent'" class="percent-value">
                  {{ formatPercent(row[col.key]) }}
                </span>
                <span v-else-if="col.type === 'number'" class="number-value">
                  {{ formatNumber(row[col.key]) }}
                </span>
                <span v-else>{{ row[col.key] }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 图表类型 - 使用 ECharts -->
    <div v-else-if="block.type === 'chart'" class="chart-block">
      <h4 v-if="block.data.title" class="block-title">{{ block.data.title }}</h4>
      <div class="chart-container" ref="chartContainer">
        <v-chart 
          v-if="chartOption"
          :option="chartOption" 
          :autoresize="true" 
          :style="{ width: '100%', height: chartHeight + 'px' }"
        />
      </div>
    </div>

    <!-- HTML 类型 -->
    <div v-else-if="block.type === 'html'" class="html-block">
      <h4 v-if="block.metadata?.title" class="block-title">{{ block.metadata.title }}</h4>
      <div class="html-content" v-html="block.data"></div>
    </div>

    <!-- Markdown 类型 -->
    <div v-else-if="block.type === 'markdown'" class="markdown-block">
      <h4 v-if="block.metadata?.title" class="block-title">{{ block.metadata.title }}</h4>
      <div class="markdown-content" v-html="renderedMarkdown"></div>
    </div>

    <!-- 指标卡片类型 -->
    <div v-else-if="block.type === 'metrics'" class="metrics-block">
      <div class="metrics-grid" :class="`metrics-${block.metadata?.layout || 'horizontal'}`">
        <div v-for="(metric, index) in block.data" :key="index" class="metric-card">
          <div class="metric-label">{{ metric.label }}</div>
          <div class="metric-value">
            {{ formatMetricValue(metric.value, metric.format) }}
          </div>
          <div v-if="metric.changeRate !== undefined" 
               :class="['metric-trend', metric.trend || 'flat']">
            <span class="trend-icon">{{ metric.trend === 'up' ? '↑' : metric.trend === 'down' ? '↓' : '→' }}</span>
            <span class="trend-value">{{ Math.abs(metric.changeRate * 100).toFixed(1) }}%</span>
            <span v-if="metric.compareLabel" class="compare-label">{{ metric.compareLabel }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 未知类型 -->
    <div v-else class="unknown-block">
      <pre>{{ JSON.stringify(block, null, 2) }}</pre>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, onMounted, watch, nextTick } from 'vue'
import { marked } from 'marked'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { BarChart, LineChart, PieChart, ScatterChart } from 'echarts/charts'
import { 
  TitleComponent, 
  TooltipComponent, 
  LegendComponent,
  GridComponent,
  DatasetComponent,
  TransformComponent 
} from 'echarts/components'
import VChart from 'vue-echarts'

// 注册 ECharts 组件
use([
  CanvasRenderer,
  BarChart,
  LineChart,
  PieChart,
  ScatterChart,
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  GridComponent,
  DatasetComponent,
  TransformComponent
])

const props = defineProps({
  block: {
    type: Object,
    required: true
  }
})

const chartContainer = ref(null)
const chartHeight = ref(350)

// 渲染 Markdown
const renderedMarkdown = computed(() => {
  if (props.block.type !== 'markdown' || !props.block.data) return ''
  return marked(props.block.data)
})

// 构建 ECharts 配置
const chartOption = computed(() => {
  if (props.block.type !== 'chart' || !props.block.data) return null
  
  const { chartType, dataset, xAxis, yAxis, title, series } = props.block.data
  
  // 基础配置
  const baseOption = {
    title: {
      text: title || '',
      left: 'center',
      textStyle: {
        fontSize: 16,
        fontWeight: 'normal'
      }
    },
    tooltip: {
      trigger: chartType === 'pie' ? 'item' : 'axis',
      formatter: getTooltipFormatter(chartType, yAxis)
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true
    }
  }
  
  // 根据图表类型生成配置
  switch (chartType) {
    case 'bar':
      return {
        ...baseOption,
        xAxis: {
          type: 'category',
          data: dataset.map(d => d[xAxis.key]),
          axisLabel: { rotate: 30 }
        },
        yAxis: {
          type: 'value',
          axisLabel: {
            formatter: yAxis?.format === 'currency' ? '¥{value}' : '{value}'
          }
        },
        series: [{
          type: 'bar',
          data: dataset.map(d => d[yAxis.key]),
          itemStyle: {
            color: {
              type: 'linear',
              x: 0, y: 0, x2: 0, y2: 1,
              colorStops: [
                { offset: 0, color: '#5B8FF9' },
                { offset: 1, color: '#61DDAA' }
              ]
            }
          },
          emphasis: {
            itemStyle: {
              color: '#5AD8A6'
            }
          }
        }]
      }
      
    case 'line':
      return {
        ...baseOption,
        xAxis: {
          type: 'category',
          data: dataset.map(d => d[xAxis.key]),
          boundaryGap: false
        },
        yAxis: {
          type: 'value',
          axisLabel: {
            formatter: yAxis?.format === 'currency' ? '¥{value}' : '{value}'
          }
        },
        series: [{
          type: 'line',
          data: dataset.map(d => d[yAxis.key]),
          smooth: true,
          areaStyle: {
            color: {
              type: 'linear',
              x: 0, y: 0, x2: 0, y2: 1,
              colorStops: [
                { offset: 0, color: 'rgba(91, 143, 249, 0.3)' },
                { offset: 1, color: 'rgba(91, 143, 249, 0.05)' }
              ]
            }
          },
          lineStyle: { width: 3 },
          itemStyle: { color: '#5B8FF9' }
        }]
      }
      
    case 'pie':
      return {
        ...baseOption,
        tooltip: {
          trigger: 'item',
          formatter: '{b}: {c} ({d}%)'
        },
        legend: {
          orient: 'vertical',
          left: 'left'
        },
        series: [{
          type: 'pie',
          radius: ['40%', '70%'],
          center: ['50%', '55%'],
          data: dataset.map(d => ({
            name: d[xAxis.key],
            value: d[yAxis.key]
          })),
          emphasis: {
            itemStyle: {
              shadowBlur: 10,
              shadowOffsetX: 0,
              shadowColor: 'rgba(0, 0, 0, 0.5)'
            }
          },
          label: {
            show: true,
            formatter: '{b}: {d}%'
          }
        }]
      }
      
    case 'scatter':
      return {
        ...baseOption,
        xAxis: { type: 'value' },
        yAxis: { type: 'value' },
        series: [{
          type: 'scatter',
          data: dataset.map(d => [d[xAxis.key], d[yAxis.key]]),
          symbolSize: 10,
          itemStyle: { color: '#5B8FF9' }
        }]
      }
      
    default:
      return baseOption
  }
})

// Tooltip 格式化
function getTooltipFormatter(chartType, yAxis) {
  if (chartType === 'bar' || chartType === 'line') {
    if (yAxis?.format === 'currency') {
      return '{b}<br/>¥{c}'
    }
    return '{b}<br/>{c}'
  }
  return null
}

// 列样式
function getColStyle(col) {
  const style = {}
  if (col.type === 'number' || col.format === 'currency' || col.format === 'percent') {
    style.textAlign = 'right'
  }
  return style
}

// 格式化货币
function formatCurrency(value) {
  if (value === null || value === undefined) return '-'
  return '¥' + Number(value).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

// 格式化百分比
function formatPercent(value) {
  if (value === null || value === undefined) return '-'
  return (Number(value) * 100).toFixed(1) + '%'
}

// 格式化数字
function formatNumber(value) {
  if (value === null || value === undefined) return '-'
  return Number(value).toLocaleString('zh-CN', { minimumFractionDigits: 0, maximumFractionDigits: 2 })
}

// 格式化指标值
function formatMetricValue(value, format) {
  if (value === null || value === undefined) return '-'
  
  if (format === 'currency') {
    return '¥' + Number(value).toLocaleString('zh-CN', { minimumFractionDigits: 0, maximumFractionDigits: 0 })
  }
  if (format === 'percent') {
    return (Number(value) * 100).toFixed(1) + '%'
  }
  if (typeof value === 'number') {
    return Number(value).toLocaleString('zh-CN', { minimumFractionDigits: 0, maximumFractionDigits: 0 })
  }
  return value
}

// 监听图表数据变化
watch(() => props.block, () => {
  if (props.block.type === 'chart') {
    nextTick(() => {
      chartHeight.value = props.block.metadata?.height || 350
    })
  }
}, { deep: true })

onMounted(() => {
  if (props.block.type === 'chart') {
    chartHeight.value = props.block.metadata?.height || 350
  }
})
</script>

<style scoped>
.content-block {
  margin-bottom: 20px;
  animation: fadeIn 0.3s ease;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.block-title {
  font-size: 1rem;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 12px;
}

.block-summary {
  font-size: 0.875rem;
  color: var(--text-secondary);
  margin-bottom: 12px;
}

/* ===== 表格样式 ===== */
.table-wrapper {
  overflow-x: auto;
  border-radius: 8px;
  border: 1px solid var(--border-color);
}

.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.875rem;
}

.data-table th,
.data-table td {
  padding: 12px 16px;
  text-align: left;
  border-bottom: 1px solid var(--border-color);
}

.data-table th {
  background: linear-gradient(135deg, var(--primary-color), var(--primary-light));
  color: white;
  font-weight: 600;
  position: sticky;
  top: 0;
}

.data-table tr:last-child td {
  border-bottom: none;
}

.data-table tr:hover {
  background: rgba(91, 143, 249, 0.05);
}

.data-table .stripe-row {
  background: var(--bg-color);
}

.data-table .currency-value {
  color: #10b981;
  font-weight: 500;
}

.data-table .percent-value {
  color: var(--primary-color);
}

.data-table .number-value {
  font-family: 'SF Mono', 'Monaco', 'Consolas', monospace;
}

/* ===== 图表样式 ===== */
.chart-block {
  padding: 16px;
  background: var(--card-bg);
  border-radius: 12px;
  border: 1px solid var(--border-color);
}

.chart-container {
  min-height: 300px;
}

/* ===== 指标卡片样式 ===== */
.metrics-grid {
  display: flex;
  gap: 16px;
}

.metrics-vertical {
  flex-direction: column;
}

.metrics-horizontal {
  flex-direction: row;
  flex-wrap: wrap;
}

.metric-card {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 12px;
  padding: 20px 24px;
  min-width: 180px;
  flex: 1;
  color: white;
  box-shadow: 0 4px 15px rgba(102, 126, 234, 0.3);
}

.metric-label {
  font-size: 0.875rem;
  opacity: 0.9;
  margin-bottom: 8px;
}

.metric-value {
  font-size: 1.75rem;
  font-weight: 700;
}

.metric-trend {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-top: 8px;
  font-size: 0.75rem;
  background: rgba(255,255,255,0.2);
  padding: 4px 8px;
  border-radius: 12px;
  width: fit-content;
}

.metric-trend.up {
  background: rgba(16, 185, 129, 0.3);
}

.metric-trend.down {
  background: rgba(239, 68, 68, 0.3);
}

.compare-label {
  opacity: 0.8;
}

/* ===== HTML 内容样式 ===== */
.html-content {
  background: var(--bg-color);
  padding: 20px;
  border-radius: 8px;
}

.html-content :deep(h1) {
  font-size: 1.5rem;
  margin-bottom: 16px;
  padding-bottom: 8px;
  border-bottom: 2px solid var(--border-color);
}

.html-content :deep(h2) {
  font-size: 1.25rem;
  margin: 24px 0 12px;
  color: var(--primary-color);
}

.html-content :deep(table) {
  width: 100%;
  border-collapse: collapse;
  margin: 16px 0;
}

.html-content :deep(th),
.html-content :deep(td) {
  padding: 8px 12px;
  border: 1px solid var(--border-color);
}

/* ===== Markdown 内容样式 ===== */
.markdown-content {
  line-height: 1.6;
}

.markdown-content :deep(h1),
.markdown-content :deep(h2),
.markdown-content :deep(h3) {
  margin: 16px 0 8px;
}

.markdown-content :deep(p) {
  margin-bottom: 12px;
}

.markdown-content :deep(code) {
  background: var(--bg-color);
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 0.875rem;
}

.markdown-content :deep(pre) {
  background: var(--bg-color);
  padding: 12px;
  border-radius: 8px;
  overflow-x: auto;
}
</style>
