import { lazy, Suspense } from 'react'
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'

// Each page loads on first visit, so opening the dashboard no longer downloads
// three.js (Hero) or the SOC console up front.
const Hero = lazy(() => import('./pages/Hero'))
const Dashboard = lazy(() => import('./pages/Dashboard'))
const PaymentSimulator = lazy(() => import('./pages/PaymentSimulator'))
const AuditHistory = lazy(() => import('./pages/AuditHistory'))
const SOCConsole = lazy(() => import('./pages/SOCConsole'))
const ArchitectureDiagram = lazy(() => import('./pages/ArchitectureDiagram'))

const PageFallback = () => <div className="min-h-screen bg-slate-950" aria-busy="true" />

function App() {
  return (
    <Router basename={import.meta.env.BASE_URL.replace(/\/$/, '')}>
      <Suspense fallback={<PageFallback />}>
      <Routes>
        {/* Full-screen standalone pages — no nav chrome */}
        <Route path="/hero" element={<Hero />} />
        <Route path="/architecture" element={<ArchitectureDiagram />} />

        {/* Standard pages with Layout */}
        <Route path="/*" element={
          <Layout>
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/payment" element={<PaymentSimulator />} />
              <Route path="/audit" element={<AuditHistory />} />
              <Route path="/soc-console" element={<SOCConsole />} />
            </Routes>
          </Layout>
        } />
      </Routes>
      </Suspense>
    </Router>
  )
}

export default App
