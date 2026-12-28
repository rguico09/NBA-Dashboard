import '@fontsource/barlow/400.css'
import '@fontsource/barlow/500.css'
import '@fontsource/barlow/600.css'
import '@fontsource/barlow/700.css'
import '@fontsource/barlow-condensed/600.css'
import './styles/base.css'
import './styles/components.css'
import './styles/pages.css'
import { PersistQueryClientProvider } from '@tanstack/react-query-persist-client'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router'
import { Layout } from './components/Layout'
import { persistOptions, queryClient } from './lib/query'
import { Bracket } from './pages/Bracket'
import { Compare } from './pages/Compare'
import { History } from './pages/History'
import { Home } from './pages/Home'
import { Injuries } from './pages/Injuries'
import { NotFound } from './pages/NotFound'
import { Player } from './pages/Player'
import { Players } from './pages/Players'
import { Records } from './pages/Records'
import { Schedule } from './pages/Schedule'
import { Standings } from './pages/Standings'
import { Team } from './pages/Team'
import { Teams } from './pages/Teams'

const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { index: true, element: <Home /> },
      { path: 'schedule', element: <Schedule /> },
      { path: 'standings', element: <Standings /> },
      { path: 'bracket', element: <Bracket /> },
      { path: 'players', element: <Players /> },
      { path: 'players/:id', element: <Player /> },
      { path: 'compare', element: <Compare /> },
      { path: 'injuries', element: <Injuries /> },
      { path: 'teams', element: <Teams /> },
      { path: 'teams/:id', element: <Team /> },
      { path: 'history', element: <History /> },
      { path: 'records', element: <Records /> },
      { path: '*', element: <NotFound /> },
    ],
  },
])

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <PersistQueryClientProvider client={queryClient} persistOptions={persistOptions}>
      <RouterProvider router={router} />
    </PersistQueryClientProvider>
  </StrictMode>,
)
