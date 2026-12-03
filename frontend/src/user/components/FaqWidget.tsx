import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, toApiError } from '../../shared/api'
import { useQuery } from '../../shared/hooks'
import { latestPeriodStart } from '../periods'

interface Question {
  intent: string
  question: string
}

interface AskResponse {
  intent: string | null
  answer: string
  matched: boolean
  supported_questions?: (Question | string)[]
}

interface Message {
  role: 'user' | 'bot'
  text: string
  failed?: { message: string; intent?: string }
  suggestions?: Question[]
}

const toQuestion = (q: Question | string): Question => (typeof q === 'string' ? { intent: '', question: q } : q)

export default function FaqWidget() {
  const [open, setOpen] = useState(false)
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [messages, setMessages] = useState<Message[]>([])
  const [sp] = useSearchParams()
  const questions = useQuery(() => api<{ items: Question[] }>('/api/faq/questions'), [], open)
  const listRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight })
  }, [messages, open])

  const ask = async (message: string, intent?: string) => {
    const text = message.trim()
    if (!text || busy) return
    setMessages((m) => [...m, { role: 'user', text }])
    setInput('')
    setBusy(true)
    try {
      const period = sp.get('period') || (await latestPeriodStart())
      const res = await api<AskResponse>('/api/faq/ask', {
        message: text,
        intent: intent || null,
        filters: { period_start: period, region_id: sp.get('region') || null, station_id: sp.get('station') || null },
      })
      setMessages((m) => [...m, { role: 'bot', text: res.answer, suggestions: res.matched ? undefined : res.supported_questions?.map(toQuestion) }])
    } catch (e) {
      const err = toApiError(e)
      setMessages((m) => [
        ...m,
        { role: 'bot', text: err.status === 403 ? '접근 권한이 없습니다' : `데이터를 불러오지 못했습니다. ${err.message}`, failed: { message: text, intent } },
      ])
    } finally {
      setBusy(false)
    }
  }

  const submit = (e: FormEvent) => {
    e.preventDefault()
    void ask(input)
  }

  const chips = (items: Question[]) => (
    <div className="faq-chips">
      {items.map((q) => (
        <button key={`${q.intent}-${q.question}`} type="button" className="chip" disabled={busy} onClick={() => void ask(q.question, q.intent)}>
          {q.question}
        </button>
      ))}
    </div>
  )

  return (
    <div className="faq">
      {open && (
        <section className="faq-panel" id="faq-panel" aria-label="FAQ 챗봇">
          <div className="faq-head">
            <strong>FAQ 챗봇</strong>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => setOpen(false)}>
              닫기
            </button>
          </div>
          <div className="faq-body" ref={listRef} aria-live="polite">
            <p className="faq-intro">현재 화면의 기간·권역·대여소 조건으로 답합니다. 아래 질문을 선택하거나 직접 입력하세요.</p>
            {questions.error ? (
              <p className="faq-error">
                지원 질문을 불러오지 못했습니다.{' '}
                <button type="button" className="link-button" onClick={questions.reload}>
                  다시 시도
                </button>
              </p>
            ) : (
              questions.data && chips(questions.data.items)
            )}
            {messages.map((m, i) => (
              <div key={i} className={`faq-msg faq-${m.role}${m.failed ? ' faq-failed' : ''}`}>
                <p className="pre">{m.text}</p>
                {m.failed && (
                  <button type="button" className="link-button" disabled={busy} onClick={() => void ask(m.failed!.message, m.failed!.intent)}>
                    다시 시도
                  </button>
                )}
                {m.suggestions && m.suggestions.length > 0 && (
                  <>
                    <p className="faq-hint">답할 수 있는 질문:</p>
                    {chips(m.suggestions)}
                  </>
                )}
              </div>
            ))}
            {busy && <p className="faq-msg faq-bot muted">답변을 찾는 중…</p>}
          </div>
          <form className="faq-form" onSubmit={submit}>
            <label htmlFor="faq-input" className="sr-only">
              질문 입력
            </label>
            <input id="faq-input" value={input} onChange={(e) => setInput(e.target.value)} placeholder="질문을 입력하세요" maxLength={200} />
            <button type="submit" className="btn btn-primary btn-sm" disabled={busy || !input.trim()}>
              보내기
            </button>
          </form>
        </section>
      )}
      <button type="button" className="faq-toggle" aria-expanded={open} aria-controls="faq-panel" onClick={() => setOpen((o) => !o)}>
        {open ? '챗봇 닫기' : 'FAQ 챗봇'}
      </button>
    </div>
  )
}
