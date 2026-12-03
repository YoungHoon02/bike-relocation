import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { useAuth } from '../shared/auth'
import { FirstMenuRedirect, NotFound, RequireAuth, RequireMenu, fromPath } from '../shared/layout'
import { Loading } from '../shared/ui'
import UserLayout, { USER_ROUTES } from './UserLayout'
import DashboardPage from './pages/DashboardPage'
import FavoritesPage from './pages/FavoritesPage'
import LoginPage from './pages/LoginPage'
import MePage from './pages/MePage'
import MyRequestDetailPage from './pages/MyRequestDetailPage'
import MyRequestsPage from './pages/MyRequestsPage'
import PasswordPage from './pages/PasswordPage'
import SignupPage from './pages/SignupPage'
import StationDetailPage from './pages/StationDetailPage'
import StationsPage from './pages/StationsPage'

function Home() {
  const { hasMenu } = useAuth()
  return hasMenu('dashboard') ? <DashboardPage /> : <FirstMenuRedirect area="USER" routes={USER_ROUTES} />
}

function GuestOnly({ children }: { children: JSX.Element }) {
  const { loading, user } = useAuth()
  const location = useLocation()
  if (loading) return <Loading />
  return user ? <Navigate to={fromPath(location.state)} replace /> : children
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<GuestOnly><LoginPage /></GuestOnly>} />
      <Route path="/signup" element={<GuestOnly><SignupPage /></GuestOnly>} />
      <Route element={<RequireAuth><UserLayout /></RequireAuth>}>
        <Route index element={<Home />} />
        <Route path="stations" element={<RequireMenu code="stations"><StationsPage /></RequireMenu>} />
        <Route path="stations/:stationId" element={<RequireMenu code="stations"><StationDetailPage /></RequireMenu>} />
        <Route path="favorites" element={<RequireMenu code="favorites"><FavoritesPage /></RequireMenu>} />
        <Route path="my-requests" element={<RequireMenu code="my_requests"><MyRequestsPage /></RequireMenu>} />
        <Route path="my-requests/:id" element={<RequireMenu code="my_requests"><MyRequestDetailPage /></RequireMenu>} />
        <Route path="me" element={<MePage />} />
        <Route path="me/password" element={<PasswordPage />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
