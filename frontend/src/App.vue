<template>
  <div class="app-container">
    <header class="header">
      <h1>DataAgent</h1>
      <p>智能数据交互系统 - 用自然语言查询和分析数据</p>
    </header>

    <main>
      <!-- 输入区域 -->
      <section class="input-section card">
        <QuestionInput
          v-model="question"
          :loading="loading"
          :quick-questions="quickQuestions"
          @submit="handleSubmit"
        />
      </section>

      <!-- 结果区域 -->
      <section class="result-section" v-if="hasResult">
        <transition name="fade">
          <ResultDisplay
            :result="result"
            :loading="loading"
            :thinking="thinking"
          />
        </transition>
      </section>

      <!-- 空状态 -->
      <section v-else class="card empty-state">
        <div class="empty-state-icon">📊</div>
        <p>输入您的问题，开始数据分析之旅</p>
        <p style="font-size: 0.875rem; margin-top: 8px;">支持：数据查询、归因分析、报告生成</p>
      </section>
    </main>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import QuestionInput from './components/QuestionInput.vue'
import ResultDisplay from './components/ResultDisplay.vue'
import { streamChat, createSession } from './services/api'

// 状态
const question = ref('')
const loading = ref(false)
const thinking = ref('')
const result = ref(null)
const sessionId = ref(null)

// 快捷问题
const quickQuestions = [
  '2024年销售额是多少？',
  '各区域销售额对比',
  '为什么2月销售额下降？',
  '生成2024年Q1运营报告'
]

// 是否有结果
const hasResult = computed(() => {
  return result.value && (
    result.value.intent ||
    result.value.sql ||
    result.value.data ||
    result.value.answer ||
    result.value.report ||
    result.value.contentBlocks?.length
  )
})

// 处理提交
async function handleSubmit() {
  if (!question.value.trim() || loading.value) return

  loading.value = true
  thinking.value = ''
  result.value = { contentBlocks: [] }

  try {
    const newSessionId = await streamChat(question.value, {
      onStart: (sid) => {
        sessionId.value = sid
      },
      onThinking: (msg) => {
        thinking.value = msg
      },
      onIntent: (intent, metadata) => {
        result.value = { ...result.value, intent, intentConfidence: metadata?.confidence }
      },
      onSql: (sql) => {
        result.value = { ...result.value, sql }
      },
      onContent: (content, sequence) => {
        // 添加内容块
        if (!result.value.contentBlocks) {
          result.value.contentBlocks = []
        }
        result.value.contentBlocks.push(content)
        result.value = { ...result.value }
      },
      onError: (error) => {
        result.value = { ...result.value, error }
      },
      onDone: (sid) => {
        loading.value = false
        thinking.value = ''
        if (sid) sessionId.value = sid
      }
    }, sessionId.value)
    
    if (newSessionId) {
      sessionId.value = newSessionId
    }
  } catch (error) {
    result.value = { error: error.message }
    loading.value = false
  }
}
</script>
