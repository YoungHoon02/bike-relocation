import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { useAuth } from '../shared/auth'
import { FirstMenuRedirect, NotFound, RequireAuth, RequireMenu, fromPath } from '../shared/layout'
import { Loading } from '../shared/ui'
import AdminLayout, { ADMIN_PREFIX, ADMIN_ROUTES } from './AdminLayout'
import InspectionsPage from './pages/InspectionsPage'
import LoginPage from './pages/LoginPage'
import MemberNewPage from './pages/MemberNewPage'
import MembersPage from './pages/MembersPage'
import PermissionsPage from './pages/PermissionsPage'
import RawDataPage from './pages/RawDataPage'
import ResultsPage from './pages/ResultsPage'

function GuestOnly({ children }: { children: JSX.Element }) {
  const { loading, user, areaMenus } = useAuth()
  const location = useLocation()
  if (loading) return <Loading />
  return user && areaMenus('ADMIN').length > 0 ? <Navigate to={fromPath(location.state)} replace /> : children
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<GuestOnly><LoginPage /></GuestOnly>} />
      <Route element={<RequireAuth><AdminLayout /></RequireAuth>}>
        <Route index element={<FirstMenuRedirect area="ADMIN" routes={ADMIN_ROUTES} basePrefix={ADMIN_PREFIX} />} />
        <Route path="members" element={<RequireMenu code="members"><MembersPage /></RequireMenu>} />
        <Route path="members/new" element={<RequireMenu code="members"><MemberNewPage /></RequireMenu>} />
        <Route path="permissions" element={<RequireMenu code="permissions"><PermissionsPage /></RequireMenu>} />
        <Route path="results" element={<RequireMenu code="results"><ResultsPage /></RequireMenu>} />
        <Route path="raw-data" element={<RequireMenu code="raw_data"><RawDataPage /></RequireMenu>} />
        <Route path="inspections" element={<RequireMenu code="inspections"><InspectionsPage /></RequireMenu>} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
