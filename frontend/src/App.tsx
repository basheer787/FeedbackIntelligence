import { useCallback, useEffect, useMemo, useState, type FormEvent, type ReactNode } from 'react'
import Papa from 'papaparse'
import {
  Activity, AlertCircle, ArrowDownToLine, ArrowRight, BarChart3, Bell, BookOpenCheck,
  CalendarDays, Check, ChevronDown, CircleHelp, Database, Filter, Globe2, Languages,
  LayoutDashboard, LifeBuoy, LoaderCircle, MessageSquareText, Search, Settings2,
  Sparkles, Upload, WandSparkles,
} from 'lucide-react'
import {
  Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer,
  Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis,
} from 'recharts'
import {
  analyzeBatch, analyzeOne, getEvaluation, getReviewEvaluation, getFeedback, getSummary, getTopics,
  health, type Feedback, type Summary, type Topic,
} from './api'

type Page = 'Overview' | 'Custom analytics' | 'Analyze feedback' | 'Batch analysis' | 'Feedback explorer' | 'Model evaluation' | 'Configuration'

const SENTIMENT: Record<string, string> = {
  positive: '#2ebc88', neutral: '#f2b544', negative: '#e85b5b', unavailable: '#9aa7b7',
}
const SENTIMENT_LABEL = (value: string) => value.charAt(0).toUpperCase() + value.slice(1)
const fmt = (n: number) => new Intl.NumberFormat().format(n)

function makeQuery(start: string, end: string, product: string) {
  const q = new URLSearchParams()
  if (start) q.set('start_date', start)
  if (end) q.set('end_date', end)
  if (product) q.set('product', product)
  return q.size ? `?${q.toString()}` : ''
}

function BubbleShape(props: any) {
  const { cx, cy, size, payload } = props
  const r = Math.max(13, Math.min(48, Math.sqrt(Number(size || 0)) * 1.15))
  const fill = SENTIMENT[payload?.sentiment] || SENTIMENT.unavailable
  return <g>
    <circle cx={cx} cy={cy} r={r + 2} fill="white" opacity=".88" />
    <circle cx={cx} cy={cy} r={r} fill={fill} opacity=".88" stroke="white" strokeWidth="2" />
    {r > 19 && <text x={cx} y={cy + 3} textAnchor="middle" fill="white" fontSize="10" fontWeight="700">
      {String(payload?.shortLabel || '').slice(0, 17)}
    </text>}
  </g>
}

function BubbleTooltip({ active, payload }: any) {
  if (!active || !payload?.length) return null
  const item = payload[0].payload as Topic
  return <div className="chart-tooltip">
    <strong>{item.label}</strong><span>{item.count} messages · {Math.round(item.share * 100)}%</span>
    <span>Most common sentiment: {SENTIMENT_LABEL(item.sentiment)}</span>
    <small>{item.keywords.slice(0, 5).join(' · ')}</small>
  </div>
}

function TopicBubbles({ topics }: { topics: Topic[] }) {
  const points = useMemo(() => topics.map((topic, index) => {
    const angle = index * 2.39996
    const radius = .18 + Math.sqrt(index) * .38
    return { ...topic, x: Math.cos(angle) * radius, y: Math.sin(angle) * radius, z: topic.count,
      shortLabel: topic.keywords.slice(0, 2).join(' ') }
  }), [topics])
  if (!topics.length) return <EmptyChart title="No topic data yet" detail="Analyze three or more messages to discover themes." />
  return <div className="bubble-chart">
    <div className="chart-legend"><span><i className="dot negative" />Negative</span><span><i className="dot neutral" />Neutral</span><span><i className="dot positive" />Positive</span><span className="legend-title">Customer sentiment</span></div>
    <ResponsiveContainer width="100%" height="100%">
      <ScatterChart margin={{ top: 14, right: 18, bottom: 8, left: 18 }}>
        <XAxis dataKey="x" type="number" hide domain={[-2.1, 2.1]} />
        <YAxis dataKey="y" type="number" hide domain={[-1.7, 1.7]} />
        <ZAxis dataKey="count" range={[220, 2200]} />
        <Tooltip content={<BubbleTooltip />} cursor={false} />
        <Scatter data={points} shape={<BubbleShape />} />
      </ScatterChart>
    </ResponsiveContainer>
  </div>
}

function EmptyChart({ title, detail }: { title: string; detail: string }) {
  return <div className="empty-chart"><div className="empty-icon"><BarChart3 size={19} /></div><strong>{title}</strong><span>{detail}</span></div>
}

function TopicList({ topics }: { topics: Topic[] }) {
  if (!topics.length) return <div className="topic-empty"><Sparkles size={20} /><span>Analyze a few messages to see recurring themes here.</span></div>
  return <div className="topic-list">
    {topics.slice(0, 10).map((topic) => <div className="topic-row" key={topic.id}>
      <div className="topic-copy"><strong title={topic.label}>{topic.label}</strong><span>{topic.count} {topic.count === 1 ? 'message' : 'messages'}</span></div>
      <div className="topic-bar"><i style={{ width: `${Math.max(8, topic.share * 100)}%` }} /></div>
      <div className="topic-percent">{(topic.share * 100).toFixed(1)}%</div>
      <span className={`sentiment-dot ${topic.sentiment}`} title={`${SENTIMENT_LABEL(topic.sentiment)} is most common`} />
    </div>)}
  </div>
}

function App() {
  const [page, setPage] = useState<Page>('Overview')
  const [summary, setSummary] = useState<Summary | null>(null)
  const [topics, setTopics] = useState<Topic[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [product, setProduct] = useState('')
  const [serverOk, setServerOk] = useState(false)
  const [search, setSearch] = useState('')

  const filterQuery = useMemo(() => makeQuery(start, end, product), [start, end, product])
  const loadDashboard = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [overview, topicResult, status] = await Promise.all([
        getSummary(filterQuery), getTopics(filterQuery), health(),
      ])
      setSummary(overview)
      setTopics(topicResult.topics)
      setServerOk(status.status === 'ok')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load the local analysis service.')
      setServerOk(false)
    } finally { setLoading(false) }
  }, [filterQuery])

  useEffect(() => { void loadDashboard() }, [loadDashboard])

  const total = summary?.total || 0
  const sentiments = summary?.sentiments || {}
  const positive = sentiments.positive || 0
  const neutral = sentiments.neutral || 0
  const negative = sentiments.negative || 0
  const goodShare = total ? `${Math.round((positive / total) * 100)}%` : '—'
  const dashboardHeading = page === 'Overview' ? 'Unified customer intelligence' : page

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Activity size={23} strokeWidth={2.6} /></div><span>Feedback<span className="brand-light">Intelligence</span></span></div>
      <div className="side-scroll">
        <div className="nav-section"><div className="nav-label">INSIGHTS</div>
          <NavItem icon={<LayoutDashboard size={18} />} label="Analytics" active={page === 'Overview'} onClick={() => setPage('Overview')} />
          <NavItem icon={<BarChart3 size={18} />} label="Custom analytics" active={page === 'Custom analytics'} onClick={() => setPage('Custom analytics')} />
        </div>
        <div className="nav-section"><div className="nav-label">APPLICATIONS</div>
          <NavItem icon={<WandSparkles size={18} />} label="Analyze feedback" active={page === 'Analyze feedback'} onClick={() => setPage('Analyze feedback')} />
          <NavItem icon={<Upload size={18} />} label="Batch analysis" active={page === 'Batch analysis'} onClick={() => setPage('Batch analysis')} />
          <NavItem icon={<MessageSquareText size={18} />} label="Feedback explorer" active={page === 'Feedback explorer'} onClick={() => setPage('Feedback explorer')} />
          <NavItem icon={<BookOpenCheck size={18} />} label="Model evaluation" active={page === 'Model evaluation'} onClick={() => setPage('Model evaluation')} />
        </div>
        <div className="nav-section"><div className="nav-label">PROJECT</div>
          <NavItem icon={<Settings2 size={18} />} label="Configuration" active={page === 'Configuration'} onClick={() => setPage('Configuration')} />
        </div>
      </div>
      <div className="sidebar-bottom">
        <div className="academic-note"><div><Sparkles size={15} /><strong>Academic prototype</strong></div><p>Model outputs are research estimates. Review the evaluation notes before interpreting results.</p></div>
        <div className="sidebar-user"><div className="avatar">FI</div><div><strong>Local workspace</strong><span>{serverOk ? 'Analysis service connected' : 'Checking local service…'}</span></div><ChevronDown size={15} /></div>
      </div>
    </aside>

    <main className="main-area">
      <header className="topbar">
        <nav className="top-nav" aria-label="Main navigation">
          <button className={page === 'Overview' ? 'top-active' : ''} onClick={() => setPage('Overview')}>Home</button>
          <button className={page === 'Model evaluation' ? 'top-active' : ''} onClick={() => setPage('Model evaluation')}>Evaluation <ChevronDown size={13} /></button>
          <button className={page === 'Custom analytics' ? 'top-active' : ''} onClick={() => setPage('Custom analytics')}>Insights <ChevronDown size={13} /></button>
          <button className={page === 'Feedback explorer' ? 'top-active' : ''} onClick={() => setPage('Feedback explorer')}>Feedback</button>
        </nav>
        <div className="top-actions"><button className="icon-button" aria-label="Help"><CircleHelp size={17} /></button><button className="icon-button" aria-label="Notifications"><Bell size={17} /></button><div className="top-avatar">FI<ChevronDown size={12} /></div></div>
      </header>

      <div className="content-wrap">
        {error && <div className="alert error-alert"><AlertCircle size={18} /><div><strong>Local analysis service unavailable</strong><span>{error} Start the FastAPI service using the README instructions.</span></div><button onClick={() => void loadDashboard()}><LoaderCircle size={16} /> Retry</button></div>}
        {page === 'Overview' && <Dashboard
          title={dashboardHeading} summary={summary} topics={topics} loading={loading} start={start} end={end} product={product}
          onStart={setStart} onEnd={setEnd} onProduct={setProduct} onReload={() => void loadDashboard()}
          onPage={setPage} total={total} positive={positive} neutral={neutral} negative={negative} goodShare={goodShare}
        />}
        {page === 'Custom analytics' && <CustomAnalytics summary={summary} topics={topics} loading={loading} />}
        {page === 'Analyze feedback' && <AnalyzePage onComplete={loadDashboard} />}
        {page === 'Batch analysis' && <BatchPage onComplete={loadDashboard} />}
        {page === 'Feedback explorer' && <ExplorerPage search={search} onSearch={setSearch} />}
        {page === 'Model evaluation' && <EvaluationPage />}
        {page === 'Configuration' && <ConfigurationPage serverOk={serverOk} />}
      </div>
      <footer className="app-footer"><span>Feedback Intelligence · NLP-40 research project</span><span>Local analysis · No API key required</span></footer>
    </main>
  </div>
}

function NavItem({ icon, label, active, onClick }: { icon: ReactNode; label: string; active: boolean; onClick: () => void }) {
  return <button className={`nav-item ${active ? 'active' : ''}`} onClick={onClick}>{icon}<span>{label}</span>{active && <i />}</button>
}

function Dashboard({ title, summary, topics, loading, start, end, product, onStart, onEnd, onProduct, onReload, onPage, total, positive, neutral, negative, goodShare }: {
  title: string; summary: Summary | null; topics: Topic[]; loading: boolean; start: string; end: string; product: string
  onStart: (v: string) => void; onEnd: (v: string) => void; onProduct: (v: string) => void; onReload: () => void
  onPage: (v: Page) => void; total: number; positive: number; neutral: number; negative: number; goodShare: string
}) {
  const trends = summary?.trends || []
  return <>
    <div className="page-heading dashboard-heading">
      <div><div className="eyebrow">ANALYTICS WORKSPACE</div><h1>{title}</h1><p>Multilingual feedback signals, recurring themes, and customer sentiment in one view.</p></div>
      <div className="heading-actions"><button className="ghost-button" onClick={onReload}><Activity size={15} /> Refresh</button><button className="primary-button" onClick={() => onPage('Analyze feedback')}><WandSparkles size={15} /> Analyze feedback</button></div>
    </div>

    <div className="filter-row">
      <div className="filter-title"><Filter size={15} /> Filters</div>
      <label className="select-wrap"><span>Product</span><select value={product} onChange={(e) => onProduct(e.target.value)}><option value="">All products</option>{(summary?.products || []).map((p) => <option key={p}>{p}</option>)}</select></label>
      <label className="date-filter"><CalendarDays size={15} /><span>From</span><input aria-label="Start date" type="date" value={start} onChange={(e) => onStart(e.target.value)} /><span>to</span><input aria-label="End date" type="date" value={end} onChange={(e) => onEnd(e.target.value)} /></label>
      {(start || end || product) && <button className="clear-filter" onClick={() => { onStart(''); onEnd(''); onProduct('') }}>Clear filters</button>}
    </div>

    <div className="metric-grid">
      <MetricCard icon={<MessageSquareText size={17} />} label="Feedback analyzed" value={fmt(total)} note="Stored analyses" color="purple" loading={loading} />
      <MetricCard icon={<Sparkles size={17} />} label="Positive" value={fmt(positive)} note={total ? `${Math.round(positive / total * 100)}% of predictions` : 'No data yet'} color="green" loading={loading} />
      <MetricCard icon={<Activity size={17} />} label="Neutral" value={fmt(neutral)} note={total ? `${Math.round(neutral / total * 100)}% of predictions` : 'No data yet'} color="gold" loading={loading} />
      <MetricCard icon={<AlertCircle size={17} />} label="Negative" value={fmt(negative)} note={total ? `${Math.round(negative / total * 100)}% of predictions` : 'No data yet'} color="red" loading={loading} />
      <MetricCard icon={<Globe2 size={17} />} label="Languages" value={fmt(Object.keys(summary?.languages || {}).filter((x) => x !== 'unknown').length)} note="Detected in feedback" color="blue" loading={loading} />
      <MetricCard icon={<BarChart3 size={17} />} label="Positive share" value={goodShare} note="Of sentiment predictions" color="violet" loading={loading} />
    </div>

    <div className="dashboard-grid">
      <section className="panel topic-usage-panel">
        <PanelHeading title="Topic usage" subtitle={`${topics.length} discovered themes`} more />
        <TopicList topics={topics} />
        {topics.length > 0 && <div className="panel-footer-note">Topic names are representative terms from exploratory TF-IDF clusters.</div>}
      </section>
      <section className="panel bubble-panel">
        <PanelHeading title="Topic breakdown" subtitle="Message volume and most common sentiment" more />
        <TopicBubbles topics={topics} />
      </section>
      <section className="panel trend-panel">
        <PanelHeading title="Feedback activity" subtitle="Sentiment by analysis date" more />
        {trends.length ? <>
          <div className="trend-legend"><span><i className="dot negative" />Negative</span><span><i className="dot neutral" />Neutral</span><span><i className="dot positive" />Positive</span></div>
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={trends} margin={{ top: 10, right: 12, left: -18, bottom: 0 }}>
              <CartesianGrid stroke="#edf0f5" vertical={false} />
              <XAxis dataKey="date" tickLine={false} axisLine={false} tick={{ fill: '#8b94a5', fontSize: 11 }} tickFormatter={(d) => new Date(`${d}T12:00:00`).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })} />
              <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fill: '#8b94a5', fontSize: 11 }} />
              <Tooltip />
              <Line type="monotone" dataKey="positive" name="Positive" stroke={SENTIMENT.positive} strokeWidth={2.5} dot={{ r: 3 }} connectNulls />
              <Line type="monotone" dataKey="neutral" name="Neutral" stroke={SENTIMENT.neutral} strokeWidth={2.5} dot={{ r: 3 }} connectNulls />
              <Line type="monotone" dataKey="negative" name="Negative" stroke={SENTIMENT.negative} strokeWidth={2.5} dot={{ r: 3 }} connectNulls />
            </LineChart>
          </ResponsiveContainer>
          <div className="chart-footnote">Dates show when messages were analyzed; original review dates are not collected.</div>
        </> : <EmptyChart title="No activity yet" detail="Trend lines appear after feedback is analyzed." />}
      </section>
      <section className="panel signals-panel">
        <PanelHeading title="Customer signals" subtitle="Evidence from analyzed feedback" more />
        <div className="sentiment-summary">
          {(['positive', 'neutral', 'negative'] as const).map((key) => <div className="sentiment-summary-row" key={key}><span className={`sentiment-dot ${key}`} /><span>{SENTIMENT_LABEL(key)}</span><div className="mini-track"><i style={{ width: `${total ? Math.max(2, (summary?.sentiments[key] || 0) / total * 100) : 0}%`, background: SENTIMENT[key] }} /></div><strong>{summary?.sentiments[key] || 0}</strong></div>)}
        </div>
        <div className="signal-divider" />
        <h4>Common negative aspects</h4>
        {summary?.negative_aspects?.length ? <div className="aspect-list">{summary.negative_aspects.slice(0, 4).map(([label, count]) => <span key={label}>{label.replace(/_/g, ' ')} <b>{count}</b></span>)}</div> : <p className="muted-copy">No supported negative aspect mentions in this view.</p>}
        <div className="language-chips">{Object.entries(summary?.languages || {}).map(([lang, count]) => <span key={lang}><Languages size={12} />{lang.toUpperCase()} <b>{count}</b></span>)}</div>
        <div className="panel-footer-note">{summary?.evidence_note}</div>
      </section>
    </div>

    <section className="panel recent-panel">
      <PanelHeading title="Recent feedback" subtitle="Latest analyzed messages" action={<button className="text-action" onClick={() => onPage('Feedback explorer')}>View all <ArrowRight size={14} /></button>} />
      {summary?.records?.length ? <div className="table-scroll"><table><thead><tr><th>FEEDBACK</th><th>SENTIMENT</th><th>LANGUAGE</th><th>PRODUCT</th><th>ANALYZED</th></tr></thead><tbody>{summary.records.slice(0, 6).map((row, index) => <tr key={row.id || index}><td className="feedback-cell">{row.feedback_text}</td><td><SentimentPill value={row.sentiment} /></td><td><span className="language-tag">{row.language.toUpperCase()}</span></td><td>{row.product || '—'}</td><td>{row.created_at ? new Date(row.created_at.replace(' ', 'T') + (row.created_at.includes('Z') ? '' : 'Z')).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }) : '—'}</td></tr>)}</tbody></table></div>
        : <EmptyChart title="No feedback analyzed yet" detail="Analyze one message or upload a CSV to start building your dashboard." />}
    </section>
  </>
}

function MetricCard({ icon, label, value, note, color, loading }: { icon: ReactNode; label: string; value: string; note: string; color: string; loading: boolean }) {
  return <div className="metric-card"><div className="metric-top"><span>{label}</span><i className={`metric-icon ${color}`}>{icon}</i></div><strong>{loading ? '···' : value}</strong><small>{note}</small></div>
}

function PanelHeading({ title, subtitle, more = false, action }: { title: string; subtitle?: string; more?: boolean; action?: ReactNode }) {
  return <div className="panel-heading"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{action || (more && <button className="more-button" aria-label={`More options for ${title}`}><span>•••</span></button>)}</div>
}

function SentimentPill({ value }: { value: string }) { return <span className={`sentiment-pill ${value}`}><i />{SENTIMENT_LABEL(value)}</span> }

function PageTitle({ eyebrow, title, detail, action }: { eyebrow: string; title: string; detail: string; action?: ReactNode }) {
  return <div className="page-heading"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{detail}</p></div>{action}</div>
}

function CustomAnalytics({ summary, topics, loading }: { summary: Summary | null; topics: Topic[]; loading: boolean }) {
  const langRows = Object.entries(summary?.languages || {}).map(([language, count]) => ({ language: language.toUpperCase(), count }))
  return <>
    <PageTitle eyebrow="INSIGHTS" title="Custom analytics" detail="Break down the feedback by sentiment, language, and discovered themes." />
    <div className="analytics-kpis"><MetricCard icon={<MessageSquareText size={17} />} label="Messages analyzed" value={fmt(summary?.total || 0)} note="In selected period" color="purple" loading={loading} /><MetricCard icon={<Globe2 size={17} />} label="Languages" value={fmt(langRows.length)} note="Detected languages" color="blue" loading={loading} /><MetricCard icon={<Sparkles size={17} />} label="Discovered topics" value={fmt(topics.length)} note="Exploratory clusters" color="violet" loading={loading} /></div>
    <div className="two-col-panels"><section className="panel"><PanelHeading title="Feedback by language" subtitle="Message count by detected language" />{langRows.length ? <ResponsiveContainer width="100%" height={300}><BarChart data={langRows} layout="vertical" margin={{ left: 4, right: 18 }}><CartesianGrid stroke="#edf0f5" horizontal={false} /><XAxis type="number" hide /><YAxis dataKey="language" type="category" width={44} axisLine={false} tickLine={false} /><Tooltip /><Bar dataKey="count" name="Messages" fill="#9860df" radius={[0, 6, 6, 0]} /></BarChart></ResponsiveContainer> : <EmptyChart title="No language data" detail="Analyze feedback to see its language mix." />}</section>
      <section className="panel"><PanelHeading title="Negative feedback aspects" subtitle="Lexical baseline mentions; review the original messages" />{summary?.negative_aspects?.length ? <div className="analytics-list">{summary.negative_aspects.map(([name, count]) => <div key={name}><span>{name.replace(/_/g, ' ')}</span><strong>{count}</strong></div>)}</div> : <EmptyChart title="No aspect signals yet" detail="Supported aspects appear when analyzed text contains known terms." />}</section></div>
  </>
}

function AnalyzePage({ onComplete }: { onComplete: () => Promise<void> }) {
  const [text, setText] = useState('')
  const [product, setProduct] = useState('')
  const [feedbackId, setFeedbackId] = useState('')
  const [language, setLanguage] = useState('')
  const [translate, setTranslate] = useState(false)
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<any>(null)
  const [error, setError] = useState('')
  const clearResult = () => { setResult(null); setError('') }
  const submit = async (event: FormEvent) => {
    event.preventDefault(); setBusy(true); setError(''); setResult(null)
    try { const value = await analyzeOne({ feedback_text: text, product: product || undefined, feedback_id: feedbackId || undefined, language: language || undefined, translate }); setResult(value); await onComplete() }
    catch (err) { setError(err instanceof Error ? err.message : 'Analysis failed.') }
    finally { setBusy(false) }
  }
  return <>
    <PageTitle eyebrow="SINGLE MESSAGE" title="Analyze feedback" detail="Run language, sentiment, keyword, and aspect analysis on one message." />
    <div className="analysis-layout"><form className="panel analysis-form" onSubmit={submit}><PanelHeading title="Customer message" subtitle="The analysis runs locally on this project." />
      <label className="field-label">Feedback text<textarea required maxLength={10000} rows={7} placeholder="Paste a customer message in English, Hindi, Spanish, or another language…" value={text} onChange={(e) => { setText(e.target.value); clearResult() }} /></label>
      <div className="field-grid"><label className="field-label">Product (optional)<input value={product} onChange={(e) => setProduct(e.target.value)} placeholder="e.g. Wireless headphones" /></label><label className="field-label">Feedback ID (optional)<input value={feedbackId} onChange={(e) => setFeedbackId(e.target.value)} placeholder="e.g. REV-204" /></label>
        <label className="field-label">Language<select value={language} onChange={(e) => { setLanguage(e.target.value); clearResult() }}><option value="">Auto detect</option><option value="en">English</option><option value="hi">Hindi</option><option value="es">Spanish</option><option value="te">Telugu</option><option value="ta">Tamil</option><option value="kn">Kannada</option><option value="ml">Malayalam</option></select></label>
      </div>
      <label className="check-option"><input type="checkbox" checked={translate} onChange={(e) => { setTranslate(e.target.checked); clearResult() }} /><span><strong>Translate non-English feedback</strong><small>Optional. Downloads model weights on first use; no API key.</small></span></label>
      {error && <div className="inline-error"><AlertCircle size={16} />{error}</div>}
      <button className="primary-button submit-button" disabled={busy || !text.trim()}>{busy ? <LoaderCircle className="spin" size={16} /> : <WandSparkles size={16} />}{busy ? 'Analyzing…' : 'Analyze feedback'}</button>
    </form>
      <section className="panel analysis-result"><PanelHeading title="Analysis result" subtitle="Predictions are estimates from the current research model." />{!result ? <EmptyChart title="Ready to analyze" detail="Your language, sentiment, and extracted signals will appear here." /> : <>
        <div className="result-banner"><div><span>Predicted sentiment</span><SentimentPill value={result.sentiment?.label || 'unavailable'} /></div><div><span>Detected language</span><strong>{result.language?.name || result.language?.code}</strong></div><div><span>Confidence</span><strong>{result.sentiment?.confidence != null ? `${Math.round(result.sentiment.confidence * 100)}%` : '—'}</strong></div></div>
        {result.sentiment?.note && (result.sentiment.status === 'ok' ? <p className="disclaimer">{result.sentiment.note}</p> : <div className="inline-error"><AlertCircle size={16} />{result.sentiment.note}</div>)}
        <div className="result-section"><h3>Extracted keywords</h3><div className="keyword-chips">{(result.keywords || []).map((item: any) => <span key={item.term}>{item.term}</span>)}</div></div>
        <div className="result-section"><h3>Aspect signals</h3>{result.aspects?.length ? <div className="analytics-list">{result.aspects.map((item: any, i: number) => <div key={`${item.aspect}-${i}`}><span>{item.aspect.replace(/_/g, ' ')}</span><SentimentPill value={item.sentiment} /></div>)}</div> : <p className="muted-copy">No supported aspect terms were found.</p>}<small className="disclaimer">Aspect signals use a heuristic baseline and are not validated production ABSA.</small></div>
        <div className="result-section"><h3>English translation</h3>{result.translation?.text ? <><p>{result.translation.text}</p><small className="disclaimer">{result.translation.translated ? `Translated locally with ${result.translation.model || 'the configured translation model'}.` : result.translation.status === 'already_english' ? 'This message is already in English.' : ''}</small></> : <p className="muted-copy">{result.translation?.status === 'disabled_by_default' ? 'Translation is off. Select “Translate non-English feedback” before analyzing to request an English translation.' : result.translation?.status === 'unsupported_language' ? 'Translation is not configured for this detected language.' : result.translation?.status === 'dependencies_missing' ? 'Translation needs the optional local transformer packages. Install requirements-models.txt, then retry.' : result.translation?.status === 'model_unavailable' ? 'The local translation model could not be loaded. Check the optional model dependencies and internet access for its first download.' : 'No translation was returned for this message.'}</p>}</div>
      </>}</section>
    </div>
  </>
}

function BatchPage({ onComplete }: { onComplete: () => Promise<void> }) {
  const [rows, setRows] = useState<Record<string, string>[]>([])
  const [columns, setColumns] = useState<string[]>([])
  const [textColumn, setTextColumn] = useState('feedback_text')
  const [idColumn, setIdColumn] = useState('feedback_id')
  const [productColumn, setProductColumn] = useState('product')
  const [results, setResults] = useState<Record<string, any>[]>([])
  const [status, setStatus] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [translate, setTranslate] = useState(false)
  const loadCsv = async (file?: File) => {
    setRows([]); setResults([]); setStatus(''); setError('')
    if (!file) return
    if (file.size > 5 * 1024 * 1024) { setError('Choose a CSV smaller than 5 MB.'); return }
    Papa.parse<Record<string, string>>(await file.text(), { header: true, skipEmptyLines: 'greedy', complete: (parsed) => {
      if (!parsed.meta.fields?.length) { setError('The CSV needs a header row.'); return }
      if (parsed.data.length > 1000) { setError('The CSV exceeds the 1,000-row limit.'); return }
      setColumns(parsed.meta.fields); setRows(parsed.data)
      setTextColumn(parsed.meta.fields.includes('feedback_text') ? 'feedback_text' : parsed.meta.fields[0])
      setIdColumn(parsed.meta.fields.includes('feedback_id') ? 'feedback_id' : '')
      setProductColumn(parsed.meta.fields.includes('product') ? 'product' : '')
      if (parsed.errors.length) setError(`${parsed.errors.length} CSV formatting issue(s) found; check the preview.`)
    } })
  }
  const submit = async () => {
    setBusy(true); setError(''); setResults([])
    try { const out = await analyzeBatch({ rows, text_column: textColumn, id_column: idColumn || undefined, product_column: productColumn || undefined, translate }); setResults(out.results); setStatus(`${out.processed} analyzed · ${out.invalid} need review`); await onComplete() }
    catch (err) { setError(err instanceof Error ? err.message : 'Batch analysis failed.') }
    finally { setBusy(false) }
  }
  const download = () => { const csv = Papa.unparse(results); const link = document.createElement('a'); link.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' })); link.download = 'feedback_analysis.csv'; link.click(); URL.revokeObjectURL(link.href) }
  return <>
    <PageTitle eyebrow="BULK WORKFLOW" title="Batch analysis" detail="Upload feedback from a CSV and analyze up to 1,000 messages at a time." />
    <section className="panel upload-panel"><PanelHeading title="Upload feedback CSV" subtitle="Files are processed locally by your project backend." />
      <label className="dropzone"><input type="file" accept=".csv,text/csv" onChange={(e) => void loadCsv(e.target.files?.[0])} /><div className="drop-icon"><Upload size={22} /></div><strong>Choose a CSV file</strong><span>or drag it here · maximum 5 MB and 1,000 rows</span><small>Expected text column: feedback_text</small></label>
      {!!rows.length && <><div className="field-grid mapping-grid"><label className="field-label">Feedback text column<select value={textColumn} onChange={(e) => setTextColumn(e.target.value)}>{columns.map((c) => <option key={c}>{c}</option>)}</select></label><label className="field-label">Feedback ID column<select value={idColumn} onChange={(e) => setIdColumn(e.target.value)}><option value="">None</option>{columns.map((c) => <option key={c}>{c}</option>)}</select></label><label className="field-label">Product column<select value={productColumn} onChange={(e) => setProductColumn(e.target.value)}><option value="">None</option>{columns.map((c) => <option key={c}>{c}</option>)}</select></label></div>
        <label className="check-option"><input type="checkbox" checked={translate} onChange={(e) => setTranslate(e.target.checked)} /><span><strong>Translate non-English feedback before sentiment analysis</strong><small>Use English translation for languages without a direct review sentiment model. First use downloads model weights; translation works only for supported languages.</small></span></label>
        <div className="upload-summary"><span><Check size={15} />{rows.length} rows ready</span><button className="primary-button" disabled={busy || !textColumn} onClick={() => void submit()}>{busy ? <LoaderCircle className="spin" size={16} /> : <WandSparkles size={16} />}{busy ? 'Analyzing rows…' : 'Analyze CSV'}</button></div>
      </>}
      {error && <div className="inline-error"><AlertCircle size={16} />{error}</div>}
    </section>
    {status && <section className="panel result-batch"><div className="batch-result-head"><div><h2>Batch complete</h2><p>{status}</p></div><button className="secondary-button" onClick={download}><ArrowDownToLine size={15} /> Download results</button></div><div className="table-scroll"><table><thead><tr><th>ROW</th><th>FEEDBACK</th><th>LANGUAGE</th><th>SENTIMENT</th><th>ENGLISH TRANSLATION</th><th>STATUS</th></tr></thead><tbody>{results.slice(0, 50).map((r, i) => <tr key={i}><td>{r.row}</td><td className="feedback-cell">{r.feedback_text || r.error}</td><td>{r.language?.toUpperCase() || '—'}</td><td>{r.sentiment ? <><SentimentPill value={r.sentiment} />{r.sentiment_note && <small className="disclaimer">{r.sentiment_note}</small>}</> : '—'}</td><td className="feedback-cell">{r.translation || '—'}</td><td>{r.status}</td></tr>)}</tbody></table></div></section>}
  </>
}

function ExplorerPage({ search, onSearch }: { search: string; onSearch: (v: string) => void }) {
  const [sentiment, setSentiment] = useState('')
  const [language, setLanguage] = useState('')
  const [rows, setRows] = useState<Feedback[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => { const timer = setTimeout(() => { const q = new URLSearchParams(); if (search) q.set('search', search); if (sentiment) q.set('sentiment', sentiment); if (language) q.set('language', language); void getFeedback(q.size ? `?${q}` : '').then((v) => setRows(v.records)).catch((e) => setError(e.message)).finally(() => setLoading(false)) }, 250); return () => clearTimeout(timer) }, [search, sentiment, language])
  return <>
    <PageTitle eyebrow="RECORDS" title="Feedback explorer" detail="Search analyzed messages and filter by model output or detected language." />
    <section className="panel explorer-panel"><div className="explorer-controls"><label className="search-box"><Search size={16} /><input value={search} onChange={(e) => onSearch(e.target.value)} placeholder="Search feedback text…" /></label><select value={sentiment} onChange={(e) => setSentiment(e.target.value)}><option value="">All sentiments</option><option value="positive">Positive</option><option value="neutral">Neutral</option><option value="negative">Negative</option></select><select value={language} onChange={(e) => setLanguage(e.target.value)}><option value="">All languages</option>{[...new Set(rows.map((r) => r.language))].map((l) => <option key={l}>{l}</option>)}</select></div>
      {error ? <div className="inline-error">{error}</div> : loading ? <p className="muted-copy">Loading feedback…</p> : rows.length ? <div className="table-scroll"><table><thead><tr><th>FEEDBACK</th><th>SENTIMENT</th><th>LANGUAGE</th><th>PRODUCT</th><th>CONFIDENCE</th><th>DATE ANALYZED</th></tr></thead><tbody>{rows.map((r, i) => <tr key={r.id || i}><td className="feedback-cell">{r.feedback_text}</td><td><SentimentPill value={r.sentiment} /></td><td><span className="language-tag">{r.language.toUpperCase()}</span></td><td>{r.product || '—'}</td><td>{r.confidence != null ? `${Math.round(r.confidence * 100)}%` : '—'}</td><td>{r.created_at?.slice(0, 16) || '—'}</td></tr>)}</tbody></table></div> : <EmptyChart title="No matching feedback" detail="Try changing a filter or analyze more messages." />}
    </section>
  </>
}

function EvaluationPage() {
  const [evaluation, setEvaluation] = useState<Record<string, any> | null>(null)
  const [reviewEvaluation, setReviewEvaluation] = useState<Record<string, any> | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    void getEvaluation().then(setEvaluation).catch((e) => setError(e.message))
    void getReviewEvaluation().then(setReviewEvaluation).catch(() => setReviewEvaluation(null))
  }, [])
  const test = evaluation?.test
  const reviewModels = reviewEvaluation?.models || []
  const reviewModel = reviewModels.find((model: any) => model.name?.includes('MiniLM')) || reviewModels[0]
  const reviewTest = reviewModel?.test
  return <>
    <PageTitle eyebrow="EXPERIMENTS" title="Model evaluation" detail="Separate held-out results for customer reviews and social-media text." />
    {error ? <div className="alert error-alert"><AlertCircle size={18} /><div><strong>Evaluation report unavailable</strong><span>{error}</span></div></div> : !evaluation ? <p className="muted-copy">Loading measured results…</p> : <>
      {reviewEvaluation && reviewTest && <>
        <div className="eval-banner"><BookOpenCheck size={18} /><div><strong>Customer-review benchmark · MARC</strong><span>Held-out languages: {Object.values(reviewEvaluation.language_names || {}).join(', ')}. Labels are derived from star ratings, not human sentiment annotations.</span></div></div>
        <div className="eval-metrics">{[['Accuracy', reviewTest.accuracy], ['Macro precision', reviewTest.macro_precision], ['Macro recall', reviewTest.macro_recall], ['Macro F1', reviewTest.macro_f1]].map(([label, value]) => <MetricCard key={String(label)} icon={<BarChart3 size={17} />} label={String(label)} value={typeof value === 'number' ? `${(value * 100).toFixed(1)}%` : '—'} note={`Review test split · n=${reviewTest.support}`} color="violet" loading={false} />)}</div>
        <section className="panel"><PanelHeading title="Review baseline vs. multilingual model" subtitle={`Train / validation / test: ${reviewEvaluation.split_sizes?.train} / ${reviewEvaluation.split_sizes?.validation} / ${reviewEvaluation.split_sizes?.test}`} /><div className="table-scroll"><table><thead><tr><th>MODEL</th><th>VALIDATION ACCURACY</th><th>VALIDATION MACRO F1</th><th>TEST ACCURACY</th><th>TEST MACRO F1</th></tr></thead><tbody>{reviewModels.map((model: any) => <tr key={model.name}><td>{model.name}</td><td>{(model.validation.accuracy * 100).toFixed(1)}%</td><td>{(model.validation.macro_f1 * 100).toFixed(1)}%</td><td>{(model.test.accuracy * 100).toFixed(1)}%</td><td>{(model.test.macro_f1 * 100).toFixed(1)}%</td></tr>)}</tbody></table></div></section>
        <section className="panel"><PanelHeading title="Customer-review results by language" subtitle={`${reviewModel.name} · held-out test`} /><div className="table-scroll"><table><thead><tr><th>LANGUAGE</th><th>ACCURACY</th><th>MACRO F1</th><th>SUPPORT</th></tr></thead><tbody>{Object.entries(reviewModel.per_language_test || {}).map(([lang, row]: [string, any]) => <tr key={lang}><td>{reviewEvaluation.language_names?.[lang] || lang.toUpperCase()}</td><td>{(row.accuracy * 100).toFixed(1)}%</td><td>{(row.macro_f1 * 100).toFixed(1)}%</td><td>{row.support}</td></tr>)}</tbody></table></div></section>
        <section className="panel"><PanelHeading title="Review-model held-out errors" subtitle="Examples are rating-derived test errors for analysis, not hidden evaluation inputs." />{(reviewModel.test_errors || []).map((item: any, index: number) => <p key={`${item.language}-${index}`}><strong>{item.language_name} · {item.stars} stars · {item.gold} → {item.prediction}:</strong> {item.text}</p>)}</section>
      </>}
      {!reviewEvaluation && <div className="eval-banner"><BookOpenCheck size={18} /><div><strong>Customer-review report not available</strong><span>Generate it with the review comparison script to view review-domain scores here.</span></div></div>}
      <section className="panel"><PanelHeading title="Earlier tweet benchmark" subtitle={`${evaluation.model} · held-out n=${evaluation.split_sizes?.test || '—'}`} /><div className="eval-metrics">{[['Accuracy', test?.accuracy], ['Macro precision', test?.macro_precision], ['Macro recall', test?.macro_recall], ['Macro F1', test?.macro_f1]].map(([label, value]) => <MetricCard key={String(label)} icon={<BarChart3 size={17} />} label={String(label)} value={typeof value === 'number' ? `${(value * 100).toFixed(1)}%` : '—'} note="Tweet test split" color="violet" loading={false} />)}</div><p className="disclaimer">Tweet-domain measurements are separate from customer-review metrics. Neither benchmark validates Malayalam or Telugu sentiment.</p></section>
      <section className="panel"><PanelHeading title="Translation evaluation" subtitle="Translation can be requested from Analyze Feedback." /><p className="muted-copy">Translation quality is not scored because human reference translations are unavailable. The local Helsinki-NLP OPUS-MT model produces per-message estimates; translated sentiment for languages outside the review benchmark has not been evaluated end-to-end.</p></section>
    </>}
  </>
}

function ConfigurationPage({ serverOk }: { serverOk: boolean }) {
  return <>
    <PageTitle eyebrow="PROJECT SETTINGS" title="Configuration" detail="A quick view of how this academic prototype runs on your computer." />
    <div className="config-grid"><section className="panel"><PanelHeading title="Local services" subtitle="No cloud account or credential required" />
      <div className="config-row"><span><Activity size={17} /> Local analysis API</span><strong className={serverOk ? 'status-ok' : 'status-bad'}><i />{serverOk ? 'Connected' : 'Unavailable'}</strong></div>
      <div className="config-row"><span><Database size={17} /> Feedback database</span><strong className="status-ok"><i />SQLite · automatic</strong></div>
      <div className="config-row"><span><WandSparkles size={17} /> Sentiment model</span><strong>Local TF-IDF baseline</strong></div>
      <div className="config-row"><span><Languages size={17} /> Translation</span><strong>Optional · off by default</strong></div>
    </section><section className="panel"><PanelHeading title="What runs locally" />
      <p className="config-copy">The React interface calls a FastAPI service on your computer. The service runs the Python NLP modules and saves results in <code>data/feedback.sqlite3</code>. The database is created automatically; there is no separate database server to configure.</p>
      <p className="config-copy"><strong>No API keys are used.</strong> Translation may download model weights when enabled for the first time. The normal dashboard and sentiment pipeline do not call a paid external API.</p>
      <div className="config-note"><LifeBuoy size={17} /><span>For run commands, see the project README. Keep the API and frontend terminals open during the demo.</span></div>
    </section></div>
  </>
}

export default App
