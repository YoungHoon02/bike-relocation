import { useSearchParams } from 'react-router-dom'
import { PageHeader } from '../../shared/ui'
import Delegations from '../components/Delegations'
import MenuSettings from '../components/MenuSettings'
import PermissionLogs from '../components/PermissionLogs'
import PermissionMatrix from '../components/PermissionMatrix'

const TABS = [
  { key: 'matrix', label: '권한 설정' },
  { key: 'menus', label: '메뉴 설정' },
  { key: 'delegations', label: '위임 범위' },
  { key: 'logs', label: '권한 변경 기록' },
]

export default function PermissionsPage() {
  const [sp, setSp] = useSearchParams()
  const tab = TABS.some((t) => t.key === sp.get('tab')) ? sp.get('tab')! : 'matrix'

  return (
    <>
      <PageHeader title="권한·메뉴 관리" />
      <div className="tabs" role="tablist" aria-label="권한·메뉴 관리">
        {TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            role="tab"
            id={`tab-${t.key}`}
            aria-selected={tab === t.key}
            aria-controls={`panel-${t.key}`}
            className="tab"
            onClick={() => setSp({ tab: t.key })}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
        {tab === 'matrix' && <PermissionMatrix />}
        {tab === 'menus' && <MenuSettings />}
        {tab === 'delegations' && <Delegations />}
        {tab === 'logs' && <PermissionLogs />}
      </div>
    </>
  )
}
