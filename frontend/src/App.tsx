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
  Pause,
  Play,
  ClipboardCheck,
} from 'lucide-react'
import { api, useCaps, useSeeds, useJobs, useReports } from './api'
import { State, Tag, Title, JobRows, ReportRows, ordered, names, icons, words } from './common'
import { Experiment, JobPage } from './Experiment'
import { ReportPage } from './Results'
import { Aurora, BlurText, AnimatedContent, SpotlightCard } from './Motion'
import { OverviewLaunch, PipelineOverview } from './OverviewLaunch'
import { BenchmarkReview } from './BenchmarkReview'
const links = [
  { to: '/', label: 'Overview', Icon: LayoutDashboard },
  ...Object.entries(names).map(([key, label]) => ({
    to: '/' + key,
    label,
    Icon: icons[key as keyof typeof icons],
  })),
  { to: '/benchmark-review', label: 'Review benchmark', Icon: ClipboardCheck },
  { to: '/reports', label: 'History', Icon: History },
  { to: '/settings', label: 'Settings', Icon: Settings },
]
function useHealth() {
  return useQuery({ queryKey: ['health'], queryFn: api.health, refetchInterval: 15000 })
}
export function App() {
  const [theme, setTheme] = useState(localStorage.getItem('theme') === 'light' ? 'light' : 'dark')
  const [menu, setMenu] = useState(false)
  const [motion, setMotion] = useState(() => localStorage.getItem('sach-motion') !== 'off')
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('sidebar') === 'collapsed')
  const navigation = useRef<HTMLElement>(null)
  const closeButton = useRef<HTMLButtonElement>(null)
  const openButton = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    if (!menu) return
    closeButton.current?.focus()
    const desktop = window.matchMedia('(min-width:961px)')
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    const dismiss = () => {
      if (desktop.matches) {
        setMenu(false)
        requestAnimationFrame(() => navigation.current?.querySelector<HTMLAnchorElement>('a[aria-current="page"]')?.focus())
      }
    }
    desktop.addEventListener('change', dismiss)
    return () => {
      desktop.removeEventListener('change', dismiss)
      document.body.style.overflow = previousOverflow
    }
  }, [menu])
  function close() {
    setMenu(false)
    requestAnimationFrame(() => openButton.current?.focus())
  }
  const health = useHealth()
  const client = useQueryClient()
  const { pathname } = useLocation()
  const current = links.find((l) => l.to === pathname || (l.to !== '/' && pathname.startsWith(l.to + '/'))) ?? links[0]
  useEffect(() => {
    localStorage.setItem('sidebar', collapsed ? 'collapsed' : 'expanded')
  }, [collapsed])
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('theme', theme)
  }, [theme])
  useEffect(() => {
    window.scrollTo(0, 0)
    document.title = current.label + ' · Sach-Check'
  }, [pathname, current])
  useEffect(() => { localStorage.setItem('sach-motion', motion ? 'on' : 'off') }, [motion])
  const toggleMotion = () => setMotion((value) => !value)
  const toggle = () => setTheme(theme === 'dark' ? 'light' : 'dark')
  return (
    <div
      data-motion={motion ? 'on' : 'off'}
      className={'shell' + (menu ? ' opened' : '') + (collapsed ? ' sidebar-collapsed' : '')}
      onKeyDown={(e) => {
        if (!menu) return
        if (e.key === 'Escape') {
          e.preventDefault()
          close()
        } else if (e.key === 'Tab') {
          const items = navigation.current?.querySelectorAll<HTMLElement>('button:not([disabled]), a[href]')
          if (!items?.length) return
          const first = items[0], last = items[items.length - 1]
          if (e.shiftKey && document.activeElement === first) {
            e.preventDefault()
            last.focus()
          } else if (!e.shiftKey && document.activeElement === last) {
            e.preventDefault()
            first.focus()
          }
        }
      }}
    >
      <a className="skip" href="#content" inert={menu}>
        Skip to content
      </a>
      {menu && (
        <button className="shade" aria-label="Dismiss navigation" tabIndex={-1} onClick={close} />
      )}
      <aside id="workspace-navigation" ref={navigation} role={menu ? "dialog" : undefined} aria-modal={menu || undefined} aria-label={menu ? "Navigation menu" : undefined}>
        <div className="brand">
          <div className="brand-mark"><svg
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
          </svg></div>
          <div className="brand-copy">
            Sach-Check<small>AI Arena</small>
          </div>
          <button className="mobile" ref={closeButton} aria-label="Close menu" onClick={close}>
            <X />
          </button>
        </div>
        <nav aria-label="Workspace navigation">
          {links.map(({ to, label, Icon }, i) => (
            <div key={to}>
              {i === 0 && <small>Workspace</small>}
              {i === 5 && <small>Manage</small>}
              <NavLink to={to} end={to === '/'} aria-label={label} title={label} onClick={() => { if (menu) close() }}>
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
            aria-controls="workspace-navigation"
            aria-label="Open navigation"
            onClick={() => setMenu(true)}
          >
            <Menu />
          </button>
          <button
            type="button"
            className="icon sidebar-toggle desktop"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-expanded={!collapsed}
            aria-controls="workspace-navigation"
            onClick={() => setCollapsed((value) => !value)}
          >
            <PanelLeft />
          </button>
          <span className="desktop breadcrumb">Workspace</span>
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
          <AnimatedContent key={pathname}><Routes>
            <Route path="/" element={<Overview motion={motion} toggleMotion={toggleMotion} />} />
            {(Object.keys(names) as (keyof typeof names)[]).map((k) => (
              <Route key={k} path={'/' + k} element={<Experiment key={k} kind={k} />} />
            ))}
            <Route path="/reports" element={<HistoryPage />} />
            <Route path="/benchmark-review" element={<BenchmarkReview />} />
            <Route path="/reports/:id" element={<ReportPage />} />
            <Route path="/jobs/:id" element={<JobPage />} />
            <Route path="/settings" element={<Preferences theme={theme} toggle={toggle} motion={motion} toggleMotion={toggleMotion} />} />
            <Route path="*" element={<Link to="/">Return to overview</Link>} />
          </Routes></AnimatedContent>
        </main>
        <div className="mobile-dock" role="group" aria-label="Quick navigation">
          {[links[0], links[1], links[4]].map(({ to, label, Icon }) => (
            <NavLink key={to} to={to} end={to === '/'} aria-label={'Quick: ' + label}>
              <Icon aria-hidden="true" /><span>{label}</span>
            </NavLink>
          ))}
          <NavLink to="/reports" aria-label="Quick: History"><History aria-hidden="true" /><span>History</span></NavLink>
        </div>
      </div>
    </div>
  )
}
function Overview({ motion, toggleMotion }: { motion: boolean; toggleMotion: () => void }) {
  const caps = useCaps(),
    seeds = useSeeds(),
    jobs = useJobs(),
    reports = useReports()
  const items = jobs.data ?? []
  return (
    <>
      <section className="hero motion-hero">
        <Aurora />
        <div className="hero-copy">
          <h1><BlurText>Challenge. Verify.</BlurText><br />{' '}<BlurText className="trust-title">Build trust.</BlurText></h1>
          <p>Evaluate AI answers against real-world evidence.</p>
        </div>
        <div className="hero-actions">
          <Link className="primary" to="/arena">
            Open AI Arena <ArrowRight aria-hidden="true" />
          </Link>
          <Link className="hero-report" to="/reports">Open reports</Link>
          <button type="button" className="icon motion-toggle" aria-label={motion ? 'Pause motion' : 'Resume motion'}
            title={motion ? 'Pause motion' : 'Resume motion'} onClick={toggleMotion}>
            {motion ? <Pause aria-hidden="true" /> : <Play aria-hidden="true" />}
          </button>
        </div>
      </section>
      <div className="overview-launch reveal-launch"><OverviewLaunch caps={caps.data} /><PipelineOverview /></div>
      <Dashboard jobs={jobs.data} items={reports.data} recent={
        <SpotlightCard className="recent-activity">
          <div className="spread">
            <h2>Recent jobs</h2>
            <Link className="link" to="/reports">View history <ArrowRight /></Link>
          </div>
          <State q={jobs} />
          {jobs.data && <JobRows items={items.slice(0, 4)} />}
        </SpotlightCard>
      } />
      <div className="cols secondary-dashboard reveal-bottom">
        <div className="stack">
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
          <section className="execution-modes">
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
function Preferences({ theme, toggle, motion, toggleMotion }: { theme: string; toggle: () => void; motion: boolean; toggleMotion: () => void }) {
  const caps = useCaps(),
    health = useHealth()
  return (
    <>
      <Title title="Settings" sub="Server configuration is read-only." />
      <section>
        <div className="spread">
          <h2>Appearance</h2>
          <div className="appearance-controls">
            <button onClick={toggle}>Theme · {theme}</button>
            <button onClick={toggleMotion} aria-pressed={motion}>Motion effects · {motion ? 'on' : 'off'}</button>
          </div>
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
