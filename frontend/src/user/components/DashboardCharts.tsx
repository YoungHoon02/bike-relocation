import { Bar, BarChart, CartesianGrid, Cell, LabelList, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { hourLabel, num, signed } from '../../shared/format'
import type { HourlyRow, StationRow } from '../../shared/types'
import { EmptyState } from '../../shared/ui'

export const COLOR_CHECKOUT = '#007A76'
export const COLOR_RETURN = '#C4691C'
const COLOR_NEG = '#B5483D'
const AXIS = { fontSize: 12, fill: '#4A6175' }
const GRID = '#E3E9EF'

const numFmt = (v: unknown) => (typeof v === 'number' ? `${num(v)}건` : String(v))
const signedFmt = (v: unknown) => (typeof v === 'number' ? `${signed(v)}건` : String(v))

export function HourlyChart({ rows }: { rows: HourlyRow[] }) {
  const data = rows.map((r) => ({ hour: hourLabel(r.hour_start), checkout: r.checkout_count, return: r.return_count }))
  return (
    <section className="card chart-card" aria-labelledby="chart-hourly-title">
      <h2 id="chart-hourly-title" className="card-title">
        시간대별 대여·반납 비교 <small>(단위: 건)</small>
      </h2>
      {data.length === 0 ? (
        <EmptyState />
      ) : (
        <>
          <div className="chart-box" role="img" aria-label="시간대별 대여·반납 막대 차트. 아래 표에서 같은 값을 볼 수 있습니다.">
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} barGap={2}>
                <CartesianGrid vertical={false} stroke={GRID} />
                <XAxis dataKey="hour" tick={AXIS} axisLine={{ stroke: GRID }} tickLine={false} />
                <YAxis tick={AXIS} axisLine={false} tickLine={false} tickFormatter={(v: number) => num(v)} width={56} />
                <Tooltip formatter={numFmt} cursor={{ fill: 'rgba(18,48,74,0.06)' }} />
                <Legend wrapperStyle={{ fontSize: 13 }} formatter={(v: string) => <span className="legend-text">{v}</span>} />
                <Bar dataKey="checkout" name="대여" fill={COLOR_CHECKOUT} radius={[4, 4, 0, 0]} maxBarSize={36} />
                <Bar dataKey="return" name="반납" fill={COLOR_RETURN} radius={[4, 4, 0, 0]} maxBarSize={36} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <details className="chart-table">
            <summary>표로 보기</summary>
            <div className="table-wrap">
              <table className="table table-compact">
                <thead>
                  <tr>
                    <th scope="col">시간대</th>
                    <th scope="col" className="num">대여</th>
                    <th scope="col" className="num">반납</th>
                    <th scope="col" className="num">순유출</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.hour_start}>
                      <td>{hourLabel(r.hour_start)}</td>
                      <td className="num">{num(r.checkout_count)}</td>
                      <td className="num">{num(r.return_count)}</td>
                      <td className="num">{signed(r.net_outflow_count)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </>
      )}
    </section>
  )
}

export function RankingChart({ rows, onSelect }: { rows: StationRow[]; onSelect: (stationId: string) => void }) {
  const data = rows.map((r) => ({ ...r, label: r.station_name.length > 14 ? `${r.station_name.slice(0, 13)}…` : r.station_name }))
  return (
    <section className="card chart-card" aria-labelledby="chart-ranking-title">
      <h2 id="chart-ranking-title" className="card-title">
        대여소별 순유출 순위 <small>(상위 {rows.length}곳 · 단위: 건 · 막대를 누르면 상세로 이동)</small>
      </h2>
      {data.length === 0 ? (
        <EmptyState />
      ) : (
        <div className="chart-box" role="img" aria-label="대여소별 순유출 가로 막대 차트. 아래 순위표에서 같은 값을 볼 수 있습니다.">
          <ResponsiveContainer width="100%" height={Math.max(160, data.length * 34 + 40)}>
            <BarChart data={data} layout="vertical" margin={{ top: 4, right: 48, bottom: 4, left: 4 }}>
              <CartesianGrid horizontal={false} stroke={GRID} />
              <XAxis type="number" tick={AXIS} axisLine={false} tickLine={false} tickFormatter={(v: number) => signed(v)} />
              <YAxis type="category" dataKey="label" tick={AXIS} width={130} axisLine={{ stroke: GRID }} tickLine={false} interval={0} />
              <Tooltip
                formatter={signedFmt}
                labelFormatter={(_, payload) => {
                  const p = payload?.[0]?.payload as StationRow | undefined
                  return p ? `${p.station_name} (${p.station_id}) · ${p.region_name}` : ''
                }}
                cursor={{ fill: 'rgba(18,48,74,0.06)' }}
              />
              <Bar dataKey="net_outflow_count" name="순유출" radius={4} maxBarSize={22}>
                {data.map((r) => (
                  <Cell
                    key={r.station_id}
                    fill={r.net_outflow_count < 0 ? COLOR_NEG : COLOR_CHECKOUT}
                    cursor="pointer"
                    onClick={() => onSelect(r.station_id)}
                  />
                ))}
                <LabelList dataKey="net_outflow_count" position="right" formatter={(v: number) => signed(v)} style={{ fontSize: 12, fill: '#12304A' }} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  )
}
