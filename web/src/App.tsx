import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router-dom'
import Home from './pages/Home'

// The first screen ships alone; the report and its charts load when someone gets there.
const Start = lazy(() => import('./pages/Start'))
const Shell = lazy(() => import('./components/app/shell'))
const Run = lazy(() => import('./pages/Run'))
const Report = lazy(() => import('./pages/Report'))
const Brand = lazy(() => import('./pages/Brand'))
const Intake = lazy(() => import('./pages/Intake'))
const Canvas = lazy(() => import('./pages/Canvas'))
const Workspace = lazy(() => import('./pages/Workspace'))
const WorkspaceSection = lazy(() => import('./pages/Workspace').then((module) => ({ default: module.WorkspaceSection })))

export default function App() {
  return (
    <Suspense fallback={<div className="min-h-dvh bg-frost" aria-busy="true" />}>
      <Routes>
        <Route path="/" element={<Home />} />
        {/* "I'm opening a business": the research path starts here. */}
        <Route path="/open" element={<Start />} />
        <Route path="/brand" element={<Brand />} />
        <Route path="/start" element={<Intake />} />
        <Route path="/b/:id/run" element={<Run />} />
        {/* The money review: Centrix reads a statement, researches, counts and proposes. */}
        <Route path="/w/:id/run" element={<Canvas />} />
        {/* The workspace after a review: /w/:id, /spending, /savings, /loans, /taxes, /ledger, /cashflow, /actions. */}
        <Route path="/w/:id" element={<Workspace />}>
          <Route index element={<WorkspaceSection />} />
          <Route path=":section" element={<WorkspaceSection />} />
        </Route>
        {/* The report beside its sidebar, one view at a time: /b/:id, /market, /money, /taxes, /loan, /plan, /ask, /sources. */}
        <Route path="/b/:id" element={<Shell />}>
          <Route index element={<Report />} />
          <Route path=":section" element={<Report />} />
        </Route>
      </Routes>
    </Suspense>
  )
}
