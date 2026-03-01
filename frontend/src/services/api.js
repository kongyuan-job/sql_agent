/**
 * API 服务模块
 * 处理与后端的通信
 * 支持标准 API 接口和多内容类型 SSE 流式响应
 */

const API_BASE = '/api'

// ===== 内容类型定义 =====
export const ContentType = {
  TEXT: 'text',
  TABLE: 'table',
  CHART: 'chart',
  HTML: 'html',
  MARKDOWN: 'markdown',
  METRICS: 'metrics'
}

// ===== 会话管理 =====

/**
 * 创建新会话
 */
export async function createSession(userId = null, metadata = null) {
  const response = await fetch(`${API_BASE}/session`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ user_id: userId, metadata })
  })
  if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`)
  return response.json()
}

/**
 * 获取会话信息
 */
export async function getSession(sessionId) {
  const response = await fetch(`${API_BASE}/session/${sessionId}`)
  if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`)
  return response.json()
}

/**
 * 获取会话历史
 */
export async function getSessionHistory(sessionId) {
  const response = await fetch(`${API_BASE}/session/${sessionId}/history`)
  if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`)
  return response.json()
}

// ===== 对话接口 =====

/**
 * 流式对话（新接口）
 * 支持 session 和多内容类型
 */
export function streamChat(question, callbacks = {}, sessionId = null) {
  return new Promise((resolve, reject) => {
    const {
      onStart,
      onThinking,
      onIntent,
      onSql,
      onContent,
      onError,
      onDone
    } = callbacks

    fetch(`${API_BASE}/chat/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ 
        question,
        session_id: sessionId
      })
    }).then(response => {
      // 从响应头获取 session_id
      const newSessionId = response.headers.get('X-Session-Id')
      
      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      function read() {
        reader.read().then(({ done, value }) => {
          if (done) {
            onDone?.(newSessionId)
            resolve(newSessionId)
            return
          }

          buffer += decoder.decode(value, { stream: true })
          parseSSE(buffer)
          buffer = '' // 清空缓冲区，处理粘包
          read()
        })
      }

      read()
    }).catch(error => {
      onError?.(error.message)
      reject(error)
    })

    function parseSSE(text) {
      const lines = text.split('\n')
      let eventData = ''

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          eventData = line.slice(6)
          try {
            const data = JSON.parse(eventData)
            handleMessage(data)
          } catch (e) {
            // 可能是粘包，尝试累积
            console.error('Failed to parse SSE data:', eventData)
          }
        }
      }
    }

    function handleMessage(data) {
      const { type, content, metadata, session_id, sequence } = data

      switch (type) {
        case 'start':
          onStart?.(session_id)
          break
        case 'thinking':
          onThinking?.(content)
          break
        case 'intent':
          onIntent?.(content, metadata)
          break
        case 'sql':
          onSql?.(content)
          break
        case 'content':
          onContent?.(content, sequence)
          break
        case 'error':
          onError?.(content)
          break
        case 'done':
          onDone?.(session_id)
          break
      }
    }
  })
}

/**
 * 流式查询（兼容旧接口）
 */
export function streamQuery(question, callbacks = {}) {
  return new Promise((resolve, reject) => {
    const {
      onThinking,
      onIntent,
      onSql,
      onResult,
      onAnalysis,
      onReport,
      onAnswer,
      onError,
      onDone
    } = callbacks

    // 使用新接口，适配旧回调
    streamChat(question, {
      onThinking,
      onIntent,
      onSql,
      onContent: (content) => {
        // 根据内容类型分发到旧回调
        switch (content.type) {
          case 'text':
            onAnswer?.(content.data)
            break
          case 'table':
            onResult?.(content.data.rows)
            break
          case 'chart':
            // 新增图表处理
            onResult?.(content.data.dataset)
            break
          case 'html':
            onReport?.(content.data, content.metadata)
            break
          case 'metrics':
            // 指标卡片，转换为文本
            const text = content.data.map(m => `${m.label}: ${m.value}`).join('\n')
            onAnswer?.(text)
            break
        }
      },
      onError,
      onDone
    }).then(resolve).catch(reject)
  })
}

/**
 * 普通查询（非流式）
 */
export async function query(question, chatHistory = []) {
  const response = await fetch(`${API_BASE}/query`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      question,
      chat_history: chatHistory
    })
  })

  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`)
  }

  return response.json()
}

/**
 * 对话接口（同步）
 */
export async function chat(question, sessionId = null) {
  const response = await fetch(`${API_BASE}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, session_id: sessionId })
  })
  if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`)
  return response.json()
}

/**
 * 获取数据库表结构
 */
export async function getSchema() {
  const response = await fetch(`${API_BASE}/schema`)
  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`)
  }
  return response.json()
}

/**
 * 获取数据库状态
 */
export async function getDatabaseStatus() {
  const response = await fetch(`${API_BASE}/database/status`)
  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`)
  }
  return response.json()
}

/**
 * 初始化数据库
 */
export async function initDatabase(force = false) {
  const response = await fetch(`${API_BASE}/database/init`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ force })
  })

  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`)
  }
  return response.json()
}

/**
 * 健康检查
 */
export async function healthCheck() {
  const response = await fetch(`${API_BASE}/health`)
  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`)
  }
  return response.json()
}
