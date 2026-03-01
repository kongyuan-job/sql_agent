<template>
  <div class="question-input-wrapper">
    <textarea
      v-model="localQuestion"
      class="question-input"
      placeholder="请输入您的数据分析问题，例如：2024年1月销售额是多少？"
      :disabled="loading"
      @keydown.enter.ctrl="handleSubmit"
    ></textarea>

    <div class="quick-questions" v-if="quickQuestions.length">
      <span style="color: var(--text-secondary); font-size: 0.875rem; margin-right: 8px;">试试：</span>
      <button
        v-for="q in quickQuestions"
        :key="q"
        class="quick-btn"
        @click="selectQuick(q)"
        :disabled="loading"
      >
        {{ q }}
      </button>
    </div>

    <button
      class="submit-btn"
      @click="handleSubmit"
      :disabled="loading || !localQuestion.trim()"
    >
      {{ loading ? '分析中...' : '开始分析' }}
    </button>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  modelValue: {
    type: String,
    default: ''
  },
  loading: {
    type: Boolean,
    default: false
  },
  quickQuestions: {
    type: Array,
    default: () => []
  }
})

const emit = defineEmits(['update:modelValue', 'submit'])

const localQuestion = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

function selectQuick(q) {
  localQuestion.value = q
  handleSubmit()
}

function handleSubmit() {
  if (!props.loading && localQuestion.value.trim()) {
    emit('submit')
  }
}
</script>

<style scoped>
.question-input-wrapper {
  width: 100%;
}
</style>
