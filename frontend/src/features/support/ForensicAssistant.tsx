import { Headset, Minus, Send, Trash2, X } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'
import type { FormEvent, KeyboardEvent } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '../../components/ui/Button'
import { findTopic, suggestedTopics } from './knowledge'
import type { Audience, HelpTopic } from './knowledge'
import './support.css'

interface Turn {
  id: number
  topic?: HelpTopic
}

const fallback = 'I could not match that question. Try a suggested question or use a short phrase such as “upload evidence,” “saboot upload,” or “ثبوت اپ لوڈ”. For account access or a problem with a specific case, use your portal or contact your administrator.'

export function ForensicAssistant({ role = 'public' }: { role?: Audience }) {
  const [mode, setMode] = useState<'closed' | 'minimized' | 'open'>('closed')
  const [question, setQuestion] = useState('')
  const [history, setHistory] = useState<Turn[]>([])
  const id = useId()
  const input = useRef<HTMLInputElement>(null)
  const launcher = useRef<HTMLButtonElement>(null)
  const transcript = useRef<HTMLDivElement>(null)
  const nextTurn = useRef(0)
  const open = mode === 'open'

  useEffect(() => {
    if (open) input.current?.focus({ preventScroll: true })
  }, [open])

  useEffect(() => {
    const region = transcript.current
    if (open && region) region.scrollTop = region.scrollHeight
  }, [history, open])

  function dismiss(nextMode: 'minimized' | 'closed') {
    setQuestion('')
    setMode(nextMode)
    launcher.current?.focus({ preventScroll: true })
  }

  function addTurn(topic?: HelpTopic) {
    const turn = { id: nextTurn.current++, topic }
    setHistory(current => [...current.slice(-29), turn])
    setQuestion('')
    input.current?.focus({ preventScroll: true })
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (question.trim()) addTurn(findTopic(question, role))
  }

  function handleKey(event: KeyboardEvent<HTMLElement>) {
    if (event.key === 'Escape') {
      event.stopPropagation()
      dismiss('closed')
    }
  }

  return <aside className="forensic-assistant" aria-label="Help and support">
    <section id={`${id}-panel`} className="assistant-panel" role="dialog" aria-labelledby={`${id}-title`}
      hidden={!open} onKeyDown={handleKey}>
      <header className="assistant-header">
        <Headset size={21} aria-hidden="true" />
        <div><h2 id={`${id}-title`}>Forensic Assistant</h2><p>Offline Help &amp; Support</p></div>
        <Button variant="ghost" size="icon" aria-label="Minimize Forensic Assistant" onClick={() => dismiss('minimized')}>
          <Minus size={19} aria-hidden="true" />
        </Button>
        <Button variant="ghost" size="icon" aria-label="Close Forensic Assistant" onClick={() => dismiss('closed')}>
          <X size={19} aria-hidden="true" />
        </Button>
      </header>
      <div className="assistant-history" ref={transcript} role="log" aria-label="Chat history" tabIndex={0}>
        {history.length === 0 && <p className="assistant-welcome">Ask how to use the website in English, Urdu or Roman Urdu. Answers come from the built-in help guide. Keep case details and credentials out of chat.</p>}
        {history.map(({ id: turnId, topic }) => {
          const link = topic?.links?.[role] ?? topic?.links?.all
          return <div className="assistant-turn" key={turnId}>
            <p className="assistant-question" dir="auto">{topic?.question ?? 'Other question'}</p>
            <div className="assistant-answer">
              <p>{topic ? topic.roleAnswers?.[role] ?? topic.answer : fallback}</p>
              {link && (link[1].startsWith('/#')
                ? <a className="auth-link" href={link[1]} onClick={() => dismiss('closed')}>{link[0]}</a>
                : <Link className="auth-link" to={link[1]} onClick={() => dismiss('closed')}>{link[0]}</Link>)}
            </div>
          </div>
        })}
      </div>
      <div className="assistant-suggestions" aria-label="Suggested questions">
        {suggestedTopics(role).map(topic => <Button key={topic.id} size="small" variant="secondary"
          onClick={() => addTurn(topic)}>{topic.question}</Button>)}
      </div>
      <form className="assistant-form" onSubmit={submit}>
        <label className="sr-only" htmlFor={`${id}-question`}>Ask a website question</label>
        <input id={`${id}-question`} ref={input} className="ui-control" value={question} maxLength={240} dir="auto"
          placeholder="Ask about the website…" autoComplete="off" spellCheck={false}
          onChange={event => setQuestion(event.target.value)} />
        <Button type="submit" size="icon" disabled={!question.trim()} aria-label="Send question">
          <Send size={18} aria-hidden="true" />
        </Button>
      </form>
      <div className="assistant-footer">
        <Button variant="ghost" size="small" disabled={!history.length && !question} onClick={() => {
          setHistory([])
          setQuestion('')
          input.current?.focus({ preventScroll: true })
        }}><Trash2 size={15} aria-hidden="true" /> Clear chat</Button>
      </div>
    </section>
    <Button ref={launcher} className="assistant-launcher" data-minimized={mode === 'minimized'}
      size={mode === 'minimized' ? 'default' : 'icon'} aria-expanded={open} aria-controls={`${id}-panel`}
      aria-label={open ? 'Hide Forensic Assistant' : 'Open Forensic Assistant'}
      title="Forensic Assistant" onClick={() => open ? dismiss('minimized') : setMode('open')}>
      <Headset size={24} aria-hidden="true" />
      {mode === 'minimized' && <span>Forensic Assistant</span>}
    </Button>
  </aside>
}
