import { STATUS_NAMES, label, num } from './format'
import type { LogEntry } from './types'

const statusName = (s: unknown) => (typeof s === 'string' ? STATUS_NAMES[s] ?? s : '-')

export function InspectionLogTable({ logs }: { logs: LogEntry[] }) {
  if (!logs.length) return <p className="muted">처리 이력이 없습니다.</p>
  return (
    <div className="table-wrap">
      <table className="table table-compact">
        <thead>
          <tr>
            <th scope="col">시각</th>
            <th scope="col">상태 변경</th>
            <th scope="col">처리자</th>
            <th scope="col">사유</th>
            <th scope="col" className="num">재배치 수량</th>
          </tr>
        </thead>
        <tbody>
          {logs.map((l, i) => (
            <tr key={l.id ?? i}>
              <td>{l.created_at}</td>
              <td>
                {l.from_status ? `${statusName(l.from_status)} → ` : ''}
                {statusName(l.to_status)}
              </td>
              <td>{label(l.actor_name ?? l.actor ?? l.actor_display_name)}</td>
              <td className="pre">{label(l.reason)}</td>
              <td className="num">{typeof l.relocation_qty === 'number' ? num(l.relocation_qty) : '-'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
