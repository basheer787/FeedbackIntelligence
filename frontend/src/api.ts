export type Feedback = {
  id?: number
  feedback_id?: string | null
  feedback_text: string
  product?: string | null
  language: string
  sentiment: string
  confidence?: number | null
  created_at?: string
}

export type Topic = {
  id: number
  label: string
  keywords: string[]
  count: number
  share: number
  sentiment: string
  sentiment_counts: Record<string, number>
  language_counts: Record<string, number>
  examples: string[]
}

export type Summary = {
  total: number
  sentiments: Record<string, number>
  languages: Record<string, number>
  negative_count: number
  negative_aspects: [string, number][]
  negative_terms: [string, number][]
  positive_aspects: [string, number][]
  evidence_note: string
  products: string[]
  date_range: { start: string | null; end: string | null }
  records: Feedback[]
  trends: { date: string; negative?: number; neutral?: number; positive?: number; unavailable?: number }[]
}

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '')

const api = async <T,>(path: string, init?: RequestInit): Promise<T> => {
  const response = await fetch(`${API_BASE_URL}/api${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body.detail || `Request failed (${response.status})`)
  }
  return response.json() as Promise<T>
}

export const getSummary = (filters = '') => api<Summary>(`/summary${filters}`)
export const getTopics = (filters = '') => api<{ total: number; topics: Topic[]; note: string }>(`/topics${filters}`)
export const getFeedback = (filters = '') => api<{ total: number; records: Feedback[] }>(`/feedback${filters}`)
export const getEvaluation = () => api<Record<string, any>>('/evaluation')
export const getReviewEvaluation = () => api<Record<string, any>>('/evaluation/reviews')

export const analyzeOne = (payload: {
  feedback_text: string; feedback_id?: string; product?: string; language?: string; translate: boolean
}) => api<any>('/analyze', { method: 'POST', body: JSON.stringify(payload) })

export const analyzeBatch = (payload: {
  rows: Record<string, unknown>[]; text_column: string; id_column?: string; product_column?: string; translate: boolean
}) => api<{ processed: number; invalid: number; results: Record<string, any>[] }>('/batch', {
  method: 'POST', body: JSON.stringify(payload),
})

export const health = () => api<{ status: string; service: string }>('/health')
