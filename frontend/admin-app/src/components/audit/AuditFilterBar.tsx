/**
 * AuditFilterBar — Thanh lọc cho trang Audit Log.
 *
 * Controls:
 *  - Date preset (Hôm nay / 7 ngày / 30 ngày / Tuỳ chọn) + 2 input date khi Tuỳ chọn
 *  - System: multi-select chip CIC / T24
 *  - Actor: segmented Tất cả / Chuyên viên / AI Agent
 *  - User: combobox (chỉ hiện khi actor ≠ AGENT) — gọi usersService
 *  - Status: multi-select chip SUCCESS / FAILED / NOT_FOUND / TIMEOUT
 *  - lookup_key: ô text, debounce 400ms
 *  - Nâng cao (collapsible): run_id UUID
 *  - Active filter chips + nút Xóa bộ lọc
 *
 * Không sync URL ở đây — URL sync do page (index.tsx) quản lý thông qua props.
 */

import { useEffect, useRef, useState } from 'react'
import { ChevronDown, ChevronUp, RefreshCw, X } from 'lucide-react'
import type { AuditActorType, AuditLogFilter, AuditResponseStatus } from '@shared/index'
import { usersService } from '@/services/usersService'
import type { UsersOut } from '@/services/usersService'

// ─── Constants ────────────────────────────────────────────────────────────────

type DatePreset = 'today' | '7d' | '30d' | 'custom'

const DATE_PRESETS: { label: string; value: DatePreset }[] = [
  { label: 'Hôm nay', value: 'today' },
  { label: '7 ngày', value: '7d' },
  { label: '30 ngày', value: '30d' },
  { label: 'Tuỳ chọn', value: 'custom' },
]

const SYSTEMS = ['CIC', 'T24']

const STATUSES: { value: AuditResponseStatus; label: string }[] = [
  { value: 'SUCCESS', label: 'Thành công' },
  { value: 'FAILED', label: 'Lỗi' },
  { value: 'NOT_FOUND', label: 'Không tìm thấy' },
  { value: 'TIMEOUT', label: 'Timeout' },
]

// ─── Helpers ──────────────────────────────────────────────────────────────────

function isoDate(d: Date): string {
  return d.toISOString().slice(0, 10)
}

function presetToRange(preset: DatePreset): { since?: string; until?: string } {
  const now = new Date()
  const today = isoDate(now)
  if (preset === 'today') {
    return { since: `${today}T00:00:00`, until: `${today}T23:59:59` }
  }
  if (preset === '7d') {
    const d = new Date(now); d.setDate(d.getDate() - 6)
    return { since: `${isoDate(d)}T00:00:00`, until: `${today}T23:59:59` }
  }
  if (preset === '30d') {
    const d = new Date(now); d.setDate(d.getDate() - 29)
    return { since: `${isoDate(d)}T00:00:00`, until: `${today}T23:59:59` }
  }
  return {}
}

// ─── Component ────────────────────────────────────────────────────────────────

interface Props {
  filter: AuditLogFilter
  loading: boolean
  onChange: (patch: Partial<AuditLogFilter>) => void
  onRefresh: () => void
}

export function AuditFilterBar({ filter, loading, onChange, onRefresh }: Props) {
  // Date preset state (derived from filter.since/until)
  const [preset, setPreset] = useState<DatePreset>('7d')
  const [customSince, setCustomSince] = useState(filter.since?.slice(0, 10) ?? '')
  const [customUntil, setCustomUntil] = useState(filter.until?.slice(0, 10) ?? '')

  // Advanced section
  const [advanced, setAdvanced] = useState(false)
  const [runIdInput, setRunIdInput] = useState(filter.run_id ?? '')

  // lookup_key debounce
  const [lookupInput, setLookupInput] = useState(filter.lookup_key ?? '')
  const lookupTimer = useRef<ReturnType<typeof setTimeout> | null>(null)

  // User combobox
  const [users, setUsers] = useState<UsersOut[]>([])
  const [userSearch] = useState('')

  const actorType = filter.actor_type ?? null

  // Load users khi actorType !== AGENT
  useEffect(() => {
    if (actorType === 'AGENT') return
    usersService
      .list({ role: 'ANALYST', limit: 100, search: userSearch || undefined })
      .then((res) => setUsers(res.items))
      .catch(() => setUsers([]))
  }, [actorType, userSearch])

  // ── Handlers ────────────────────────────────────────────────────────────────

  function applyPreset(p: DatePreset) {
    setPreset(p)
    if (p !== 'custom') {
      onChange({ ...presetToRange(p), offset: 0 })
    }
  }

  function applyCustomRange() {
    if (!customSince || !customUntil) return
    onChange({
      since: `${customSince}T00:00:00`,
      until: `${customUntil}T23:59:59`,
      offset: 0,
    })
  }

  function toggleSystem(code: string) {
    const current = filter.system_codes ?? []
    const next = current.includes(code)
      ? current.filter((c) => c !== code)
      : [...current, code]
    onChange({ system_codes: next.length ? next : undefined, offset: 0 })
  }

  function toggleStatus(s: AuditResponseStatus) {
    const current = filter.statuses ?? []
    const next = current.includes(s)
      ? current.filter((x) => x !== s)
      : [...current, s]
    onChange({ statuses: next.length ? next : undefined, offset: 0 })
  }

  function setActor(a: AuditActorType | undefined) {
    onChange({ actor_type: a, user_id: undefined, offset: 0 })
  }

  function handleLookup(val: string) {
    setLookupInput(val)
    if (lookupTimer.current) clearTimeout(lookupTimer.current)
    lookupTimer.current = setTimeout(() => {
      onChange({ lookup_key: val || undefined, offset: 0 })
    }, 400)
  }

  function applyRunId() {
    onChange({ run_id: runIdInput || undefined, offset: 0 })
  }

  function clearAll() {
    setPreset('7d')
    setCustomSince('')
    setCustomUntil('')
    setLookupInput('')
    setRunIdInput('')
    onChange({
      ...presetToRange('7d'),
      system_codes: undefined,
      actor_type: undefined,
      user_id: undefined,
      statuses: undefined,
      lookup_key: undefined,
      run_id: undefined,
      offset: 0,
    })
  }

  // ── Active chips ──────────────────────────────────────────────────────────

  const hasActiveFilters =
    (filter.system_codes?.length ?? 0) > 0 ||
    filter.actor_type ||
    filter.user_id ||
    (filter.statuses?.length ?? 0) > 0 ||
    filter.lookup_key ||
    filter.run_id

  // ── Render ────────────────────────────────────────────────────────────────

  return (
    <div className="bg-page border border-line rounded-xl p-4 space-y-4 shadow-2xs">

      {/* Row 1: Date preset + System + Actor */}
      <div className="flex flex-wrap gap-4 items-start">

        {/* Date preset */}
        <div className="space-y-1">
          <div className="text-xs font-medium text-muted">Thời gian</div>
          <div className="flex gap-1">
            {DATE_PRESETS.map((p) => (
              <button
                key={p.value}
                type="button"
                onClick={() => applyPreset(p.value)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition cursor-pointer ${
                  preset === p.value
                    ? 'bg-brand text-brand-foreground border-brand'
                    : 'bg-page text-body border-line hover:bg-surface'
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>
          {preset === 'custom' && (
            <div className="flex gap-2 mt-1 items-center">
              <input
                type="date"
                value={customSince}
                onChange={(e) => setCustomSince(e.target.value)}
                className="px-2 py-1.5 rounded-lg text-xs border border-line bg-page text-heading focus:outline-none focus:ring-2 focus:ring-brand/30"
              />
              <span className="text-muted text-xs">→</span>
              <input
                type="date"
                value={customUntil}
                onChange={(e) => setCustomUntil(e.target.value)}
                className="px-2 py-1.5 rounded-lg text-xs border border-line bg-page text-heading focus:outline-none focus:ring-2 focus:ring-brand/30"
              />
              <button
                type="button"
                onClick={applyCustomRange}
                className="px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-brand text-brand-foreground hover:bg-brand-hover transition cursor-pointer"
              >
                Áp dụng
              </button>
            </div>
          )}
        </div>

        {/* System chips */}
        <div className="space-y-1">
          <div className="text-xs font-medium text-muted">Hệ thống</div>
          <div className="flex gap-1">
            {SYSTEMS.map((code) => {
              const active = filter.system_codes?.includes(code) ?? false
              return (
                <button
                  key={code}
                  type="button"
                  onClick={() => toggleSystem(code)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition cursor-pointer ${
                    active
                      ? code === 'CIC'
                        ? 'bg-blue-600 text-white border-blue-600'
                        : 'bg-purple-600 text-white border-purple-600'
                      : 'bg-page text-body border-line hover:bg-surface'
                  }`}
                >
                  {code}
                </button>
              )
            })}
          </div>
        </div>

        {/* Actor segmented */}
        <div className="space-y-1">
          <div className="text-xs font-medium text-muted">Người thực hiện</div>
          <div className="flex gap-1">
            {([undefined, 'USER', 'AGENT'] as (AuditActorType | undefined)[]).map((a) => {
              const label = a === undefined ? 'Tất cả' : a === 'USER' ? 'Chuyên viên' : 'AI Agent'
              const active = (filter.actor_type ?? undefined) === a
              return (
                <button
                  key={label}
                  type="button"
                  onClick={() => setActor(a)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition cursor-pointer ${
                    active
                      ? 'bg-brand text-brand-foreground border-brand'
                      : 'bg-page text-body border-line hover:bg-surface'
                  }`}
                >
                  {label}
                </button>
              )
            })}
          </div>
        </div>

        {/* Status chips */}
        <div className="space-y-1">
          <div className="text-xs font-medium text-muted">Trạng thái</div>
          <div className="flex flex-wrap gap-1">
            {STATUSES.map(({ value, label }) => {
              const active = filter.statuses?.includes(value) ?? false
              return (
                <button
                  key={value}
                  type="button"
                  onClick={() => toggleStatus(value)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition cursor-pointer ${
                    active
                      ? value === 'SUCCESS'
                        ? 'bg-emerald-600 text-white border-emerald-600'
                        : value === 'FAILED'
                          ? 'bg-red-600 text-white border-red-600'
                          : value === 'NOT_FOUND'
                            ? 'bg-amber-500 text-white border-amber-500'
                            : 'bg-orange-500 text-white border-orange-500'
                      : 'bg-page text-body border-line hover:bg-surface'
                  }`}
                >
                  {label}
                </button>
              )
            })}
          </div>
        </div>
      </div>

      {/* Row 2: lookup_key + User combobox (khi actor ≠ AGENT) + Refresh */}
      <div className="flex flex-wrap gap-3 items-end">

        {/* lookup_key */}
        <div className="flex-1 min-w-48 space-y-1">
          <div className="text-xs font-medium text-muted">Mã tra cứu (lookup_key)</div>
          <input
            type="text"
            value={lookupInput}
            onChange={(e) => handleLookup(e.target.value)}
            placeholder="Tìm theo mã CMND, MST, số tài khoản..."
            className="w-full px-3 py-2 rounded-lg bg-page border border-line text-sm text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-brand/30 focus:border-brand transition"
          />
        </div>

        {/* User combobox — ẩn khi actor_type === AGENT */}
        {actorType !== 'AGENT' && (
          <div className="min-w-48 space-y-1">
            <div className="text-xs font-medium text-muted">Chuyên viên</div>
            <select
              value={filter.user_id ?? ''}
              onChange={(e) => onChange({ user_id: e.target.value || undefined, offset: 0 })}
              className="w-full px-3 py-2 rounded-lg bg-page border border-line text-sm text-heading focus:outline-none focus:ring-2 focus:ring-brand/30 focus:border-brand transition"
            >
              <option value="">Tất cả chuyên viên</option>
              {users.map((u) => (
                <option key={u.user_id} value={u.user_id}>
                  {u.username}
                </option>
              ))}
            </select>
          </div>
        )}

        {/* Nút làm mới */}
        <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold border border-line bg-page text-heading hover:bg-surface transition shadow-2xs disabled:opacity-50 cursor-pointer"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin text-brand' : 'text-muted'}`} />
          Làm mới
        </button>
      </div>

      {/* Row 3: Advanced collapsible */}
      <div>
        <button
          type="button"
          onClick={() => setAdvanced((v) => !v)}
          className="inline-flex items-center gap-1 text-xs text-muted hover:text-heading transition cursor-pointer"
        >
          {advanced ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
          Bộ lọc nâng cao
        </button>
        {advanced && (
          <div className="mt-2 flex gap-3 items-end">
            <div className="min-w-72 space-y-1">
              <div className="text-xs font-medium text-muted">Run ID (UUID)</div>
              <input
                type="text"
                value={runIdInput}
                onChange={(e) => setRunIdInput(e.target.value)}
                placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
                className="w-full px-3 py-2 rounded-lg bg-page border border-line text-sm font-mono text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-brand/30 focus:border-brand transition"
              />
            </div>
            <button
              type="button"
              onClick={applyRunId}
              className="px-3.5 py-2 rounded-lg text-xs font-semibold bg-brand text-brand-foreground hover:bg-brand-hover transition cursor-pointer"
            >
              Lọc
            </button>
            {filter.run_id && (
              <button
                type="button"
                onClick={() => { setRunIdInput(''); onChange({ run_id: undefined, offset: 0 }) }}
                className="px-3 py-2 rounded-lg text-xs border border-line text-muted hover:text-heading hover:bg-surface transition cursor-pointer"
              >
                Xóa run_id
              </button>
            )}
          </div>
        )}
      </div>

      {/* Row 4: Active filter chips */}
      {hasActiveFilters && (
        <div className="flex flex-wrap gap-2 items-center border-t border-line pt-3">
          <span className="text-xs text-muted">Đang lọc:</span>

          {filter.system_codes?.map((c) => (
            <Chip key={c} label={c} onRemove={() => {
              const next = (filter.system_codes ?? []).filter((x) => x !== c)
              onChange({ system_codes: next.length ? next : undefined, offset: 0 })
            }} />
          ))}

          {filter.actor_type && (
            <Chip
              label={filter.actor_type === 'USER' ? 'Chuyên viên' : 'AI Agent'}
              onRemove={() => setActor(undefined)}
            />
          )}

          {filter.user_id && (
            <Chip
              label={`User: ${users.find((u) => u.user_id === filter.user_id)?.username ?? filter.user_id.slice(0, 8)}`}
              onRemove={() => onChange({ user_id: undefined, offset: 0 })}
            />
          )}

          {filter.statuses?.map((s) => (
            <Chip key={s} label={s} onRemove={() => toggleStatus(s)} />
          ))}

          {filter.lookup_key && (
            <Chip label={`lookup: ${filter.lookup_key}`} onRemove={() => { setLookupInput(''); onChange({ lookup_key: undefined, offset: 0 }) }} />
          )}

          {filter.run_id && (
            <Chip label={`run_id: …${filter.run_id.slice(-8)}`} onRemove={() => { setRunIdInput(''); onChange({ run_id: undefined, offset: 0 }) }} />
          )}

          <button
            type="button"
            onClick={clearAll}
            className="ml-auto text-xs text-red-600 hover:text-red-800 font-medium transition cursor-pointer"
          >
            Xóa bộ lọc
          </button>
        </div>
      )}
    </div>
  )
}

// ─── Chip helper ──────────────────────────────────────────────────────────────

function Chip({ label, onRemove }: { label: string; onRemove: () => void }) {
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-brand/10 text-brand border border-brand/30">
      {label}
      <button type="button" onClick={onRemove} className="hover:text-red-600 transition cursor-pointer">
        <X className="w-3 h-3" />
      </button>
    </span>
  )
}
