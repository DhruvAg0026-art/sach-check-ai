import { Dashboard, ReportBrowser } from './Dashboard'
import { useEffect, useState, useRef } from 'react'
import { Link, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  LayoutDashboard,
  History,
  Settings,
  Menu,
  X,
  Sun,
  Moon,
  ChevronRight,
  Layers,
  BookOpen,
  ArrowRight,
  PanelLeft,
  FlaskConical,
  ShieldCheck,
  Wrench,
  BarChart3,
} from 'lucide-react'
import { api, useCaps, useSeeds, useJobs, useReports } from './api'
import { State, Tag, Title, JobRows, ReportRows, ordered, names, icons, words } from './common'
import { Experiment, JobPage } from './Experiment'
import { ReportPage } from './Results'
const links = [
  { to: '/', label: 'Overview', Icon: LayoutDashboard },
  ...Object.entries(names).map(([key, label]) => ({
    to: '/' + key,
    label,
    Icon: icons[key as keyof typeof icons],
  })),
  { to: '/reports', label: 'History', Icon: History },
  { to: '/settings', label: 'Settings', Icon: Settings },
]
function useHealth() {
  return useQuery({ queryKey: ['health'], queryFn: api.health, refetchInterval: 15000 })
}
export function App() {
  const [theme, setTheme] = useState(localStorage.getItem('theme') === 'light' ? 'light' : 'dark')
  const [menu, setMenu] = useState(false)
  const closeButton = useRef<HTMLButtonElement>(null)
  const openButton = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    if (!menu) return
    closeButton.current?.focus()
    const desktop = window.matchMedia('(min-width:961px)')
    const dismiss = () => {
      if (desktop.matches) setMenu(false)
    }
    desktop.addEventListener('change', dismiss)
    return () => desktop.removeEventListener('change', dismiss)
  }, [menu])
  function close() {
    setMenu(false)
    requestAnimationFrame(() => openButton.current?.focus())
  }
  const health = useHealth()
  const client = useQueryClient()
  const { pathname } = useLocation()
  const current = links.find((l) => l.to === pathname) || links[5]
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('theme', theme)
  }, [theme])
  useEffect(() => {
    window.scrollTo(0, 0)
    document.title = current.label + ' · Sach-Check'
  }, [pathname, current])
  const toggle = () => setTheme(theme === 'dark' ? 'light' : 'dark')
  return (
    <div
      className={'shell ' + (menu ? 'opened' : '')}
      onKeyDown={(e) => {
        if (menu && e.key === 'Escape') close()
      }}
    >
      <a className="skip" href="#content">
        Skip to content
      </a>
      {menu && (
        <button className="shade" aria-label="Dismiss navigation" onClick={() => setMenu(false)} />
      )}
      <aside>
        <div className="brand">
          <svg
            viewBox="0 0 36 40"
            width="34"
            aria-hidden="true"
            fill="none"
            stroke="currentColor"
            strokeWidth="3"
            strokeLinejoin="round"
          >
            <path d="M18 2 33 10.5V28L18 37 3 28V10.5Z" />
            <path d="m10 19 6 6 11-12" />
          </svg>
          <div className="brand-copy">
            Sach-Check<small>AI ARENA</small>
          </div>
          <button className="mobile" ref={closeButton} aria-label="Close menu" onClick={close}>
            <X />
          </button>
        </div>
        <nav>
          {links.map(({ to, label, Icon }, i) => (
            <div key={to}>
              {i === 0 && <small>Workspace</small>}
              {i === 5 && <small>Manage</small>}
              <NavLink to={to} aria-label={label} title={label} onClick={() => setMenu(false)}>
                <Icon />
                <span className="nav-label">{label}</span>
              </NavLink>
            </div>
          ))}
        </nav>
        <div className="sidefoot">
          <Layers />
          <div className="sidefoot-copy">
            Local workspace<small>FastAPI · v1</small>
          </div>
        </div>
      </aside>
      <div className="frame" inert={menu}>
        <header>
          <button
            ref={openButton}
            className="mobile"
            aria-expanded={menu}
            aria-label="Open navigation"
            onClick={() => setMenu(true)}
          >
            <Menu />
          </button>
          <PanelLeft className="desktop" />
          <span className="desktop">Workspace</span>
          <ChevronRight className="desktop" />
          <strong>{pathname.startsWith('/jobs/') ? 'Job details' : current.label}</strong>
          <div className="grow" />
          <span className={'health ' + (health.isError ? 'bad' : health.data ? 'good' : '')}>
            <i />
            {health.isError ? 'Offline' : health.data ? 'Backend online' : 'Connecting'}
          </span>
          <button className="icon" aria-label="Toggle color theme" onClick={toggle}>
            {theme === 'dark' ? <Sun /> : <Moon />}
          </button>
        </header>
        <main id="content">
          {health.isError && (
            <div role="alert" className="alert">
              Backend offline. Start FastAPI, then{' '}
              <button className="link" onClick={() => client.invalidateQueries()}>
                reconnect
              </button>
              .
            </div>
          )}
          <Routes>
            <Route path="/" element={<Overview />} />
            {(Object.keys(names) as (keyof typeof names)[]).map((k) => (
              <Route key={k} path={'/' + k} element={<Experiment key={k} kind={k} />} />
            ))}
            <Route path="/reports" element={<HistoryPage />} />
            <Route path="/reports/:id" element={<ReportPage />} />
            <Route path="/jobs/:id" element={<JobPage />} />
            <Route path="/settings" element={<Preferences theme={theme} toggle={toggle} />} />
            <Route path="*" element={<Link to="/">Return to overview</Link>} />
          </Routes>
        </main>
      </div>
    </div>
  )
}
function Wave() {
  return (
    <svg className="wave" viewBox="0 0 630 230" preserveAspectRatio="none" aria-hidden="true">
      <defs>
        <linearGradient id="teal">
          <stop stopColor="#39ded0" stopOpacity="0" />
          <stop offset=".37" stopColor="#26bfca" />
          <stop offset=".74" stopColor="#5cf2d8" />
          <stop offset="1" stopColor="#39d8ee" stopOpacity=".3" />
        </linearGradient>
      </defs>
      {Array.from({ length: 38 }, (_, i) => (
        <path
          key={i}
          d={`M0 ${110 + i * 2} C 120 ${-50 + i * 4} 195 ${290 - i * 6} 340 ${108 + i * 1.9} S 510 ${-40 + i * 8} 685 ${126 - i * 2.8}`}
          stroke="url(#teal)"
          strokeWidth={i % 9 === 0 ? 1.4 : 0.75}
          opacity={i % 9 === 0 ? 0.94 : 0.54}
          fill="none"
        />
      ))}
      {Array.from({ length: 45 }, (_, i) => (
        <circle
          key={i}
          cx={110 + ((i * 137) % 520)}
          cy={15 + ((i * i * 47) % 196)}
          r={i % 4 === 0 ? 2 : 1}
          fill="#7bf6df"
          opacity=".6"
        />
      ))}
    </svg>
  )
}
function Overview() {
  const caps = useCaps(),
    seeds = useSeeds(),
    jobs = useJobs(),
    reports = useReports()
  const items = jobs.data ?? []
  const launchCards = [
    {
      to: '/arena',
      title: 'AI Arena',
      copy: 'Compare a baseline response with an adversarial challenge.',
      action: 'Open AI Arena',
      Icon: FlaskConical,
    },
    {
      to: '/verification',
      title: 'Verification',
      copy: 'Check claims against the evidence linked to a run.',
      action: 'Verify claims',
      Icon: ShieldCheck,
    },
    {
      to: '/repair',
      title: 'Answer repair',
      copy: 'Plan a correction and inspect what changed.',
      action: 'Review repairs',
      Icon: Wrench,
    },
    {
      to: '/benchmark',
      title: 'Benchmark',
      copy: 'Measure results from stored evaluation reports.',
      action: 'Open benchmark',
      Icon: BarChart3,
    },
  ]
  return (
    <>
      <section className="hero">
        <Wave />
        <div>
          <div className="eyebrow">Sach-Check AI Arena</div>
          <h1>Evaluation workspace</h1>
          <p>
            Test model responses against adversarial prompts and inspect the evidence behind each claim.
          </p>
          <div className="hero-actions">
            <Link className="primary" to="/arena">
              Open AI Arena
            </Link>
            <Link className="hero-report" to="/reports">
              Open reports
            </Link>
          </div>
        </div>
      </section>
      <section className="launchpad">
        <div className="launchpad-heading">
          <h2>Workflows</h2>
        </div>
        <div className="launch-grid">
          {launchCards.map(({ to, title, copy, action, Icon }) => (
            <Link className="launch-card" to={to} key={to}>
              <span className="launch-icon"><Icon /></span>
              <strong>{title}</strong>
              <p>{copy}</p>
              <span className="launch-go">{action}</span>
            </Link>
          ))}
        </div>
      </section>
      <Dashboard jobs={jobs.data} items={reports.data} />
      <div className="cols">
        <div className="stack">
          <section>
            <div className="spread">
              <h2>Recent jobs</h2>
              <Link className="link" to="/reports">
                View history <ArrowRight />
              </Link>
            </div>
            <State q={jobs} />
            {jobs.data && <JobRows items={items.slice(0, 4)} />}
          </section>
          <section>
            <div className="spread">
              <h2>Reports</h2>
              <Link className="link" to="/reports">
                View all <ArrowRight />
              </Link>
            </div>
            <State q={reports} />
            {reports.data && (
              <ReportRows jobs={items} items={ordered(reports.data, items).slice(0, 5)} />
            )}
          </section>
        </div>
        <div className="stack">
          <section>
            <h2>Execution modes</h2>
            <State q={caps} />
            {caps.data?.modes?.map((m) => (
              <div className="spread mode" key={m}>
                <strong>{m}</strong>
                <Tag
                  value={
                    m === 'live' ? (caps.data.live_ready.arena ? 'enabled' : 'disabled') : 'available'
                  }
                />
              </div>
            ))}
          </section>
          <section>
            <div className="spread">
              <h2>Seed library</h2>
              <Tag value={seeds.data ? seeds.data.length + ' questions' : '—'} />
            </div>
            <State q={seeds} />
            {seeds.data?.slice(0, 4).map((s) => (
              <Link className="listrow" key={s.question_id} to={'/arena?seed=' + s.question_id}>
                <BookOpen />
                <div className="grow">
                  <small>{words(s.category)}</small>
                  {s.original_question}
                </div>
                <ChevronRight />
              </Link>
            ))}
            <Link to="/arena" className="link mt-4">
              Browse questions <ArrowRight />
            </Link>
          </section>
        </div>
      </div>
    </>
  )
}
function HistoryPage() {
  const jobs = useJobs(),
    reports = useReports()

  return (
    <>
      <Title
        title="History"
        sub="Jobs are local to this server session. Published reports survive restarts."
      />
      <section>
        <h2>Current & recent jobs</h2>
        <State q={jobs} />
        {jobs.data && <JobRows items={jobs.data} />}
      </section>
      <section>
        <h2>Stored reports</h2>
        <State q={reports} />
        {reports.data && <ReportBrowser items={reports.data} jobs={jobs.data ?? []} />}
      </section>
    </>
  )
}
function Preferences({ theme, toggle }: { theme: string; toggle: () => void }) {
  const caps = useCaps(),
    health = useHealth()
  return (
    <>
      <Title title="Settings" sub="Server configuration is read-only." />
      <section>
        <div className="spread">
          <h2>Appearance</h2>
          <button onClick={toggle}>Theme · {theme}</button>
        </div>
      </section>
      <State q={caps} />
      {caps.data && (
        <div className="pair">
          <section>
            <h2>Connectivity</h2>
            <div className="spread mode">
              Backend
              <Tag value={health.isError ? 'offline' : health.data ? 'online' : 'checking'} />
            </div>
            <p>Modes · {caps.data.modes?.join(', ')}</p>
            <h3>Configured providers</h3>
            {Object.entries(caps.data.providers_configured).map(([k, v]) => (
              <div key={k} className="spread mode">
                {k}
                <Tag value={v ? 'configured' : 'unavailable'} />
              </div>
            ))}
          </section>
          <section>
            <h2>Server limits</h2>
            {Object.entries({
              ...caps.data.limits,
              max_rounds: caps.data.max_rounds,
              max_request_bytes: caps.data.max_request_bytes,
            })
              .filter(([k]) => k.startsWith('max_'))
              .map(([k, v]) => (
                <div key={k} className="spread mode">
                  {words(k)}
                  <strong>{String(v)}</strong>
                </div>
              ))}
            <h3>Live operations</h3>
            {Object.entries(caps.data.live_ready).map(([k, v]) => (
              <div className="spread mode" key={k}>
                {words(k)}
                <Tag value={v ? 'enabled' : 'disabled'} />
              </div>
            ))}
          </section>
        </div>
      )}
    </>
  )
}
