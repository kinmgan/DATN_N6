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
import { ChevronDown, ChevronUp, X } from 'lucide-react'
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
  { value: 'TIMEOUT', label: 'Quá thời gian' },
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
  onChange: (patch: Partial<AuditLogFilter>) => void
}

export function AuditFilterBar({ filter, onChange }: Props) {
  // Date preset state (derived from filter.since/until)
  const [preset, setPreset] = useState<DatePreset>('7d')
  const [customSince, setCustomSince] = useState(filter.since?.slice(0, 10) ?? '')
  const [customUntil, setCustomUntil] = useState(filter.until?.slice(0, 10) ?? '')
  const [dateError, setDateError] = useState<string | null>(null)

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
    setDateError(null)
    if (p !== 'custom') {
      onChange({ ...presetToRange(p), offset: 0 })
    }
  }

  function applyCustomRange() {
    if (!customSince && !customUntil) {
      setDateError('Vui lòng chọn ít nhất một mốc ngày.')
      return
    }
    if (customSince && customUntil && customSince > customUntil) {
      setDateError('Ngày bắt đầu phải nhỏ hơn hoặc bằng ngày kết thúc.')
      return
    }
    setDateError(null)
    onChange({
      since: customSince ? `${customSince}T00:00:00` : undefined,
      until: customUntil ? `${customUntil}T23:59:59` : undefined,
      offset: 0,
    })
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

  const selectCls =
    'px-2.5 py-1.5 rounded-lg bg-surface-elevated border border-line text-sm text-heading focus:outline-none focus:ring-2 focus:ring-brand/20 focus:border-brand transition cursor-pointer'

  return (
    <div className="bg-surface-elevated border border-line rounded-xl px-4 py-3 space-y-2 shadow-2xs">

      <div className="flex flex-wrap gap-2 items-center">
        <select
          value={preset}
          onChange={(e) => applyPreset(e.target.value as DatePreset)}
          className={selectCls}
          aria-label="Thời gian"
        >
          {DATE_PRESETS.map((p) => (
            <option key={p.value} value={p.value}>{p.label}</option>
          ))}
        </select>

        {preset === 'custom' && (
          <div className="flex flex-col gap-1">
            <div className="flex gap-1.5 items-center">
              <input
                type="date"
                value={customSince}
                onChange={(e) => { setCustomSince(e.target.value); setDateError(null) }}
                className="px-2 py-1.5 rounded-md text-sm border border-line bg-page text-heading focus:outline-none focus:ring-2 focus:ring-brand/30"
              />
              <span className="text-muted text-xs">→</span>
              <input
                type="date"
                value={customUntil}
                onChange={(e) => { setCustomUntil(e.target.value); setDateError(null) }}
                className="px-2 py-1.5 rounded-md text-sm border border-line bg-page text-heading focus:outline-none focus:ring-2 focus:ring-brand/30"
              />
              <button
                type="button"
                onClick={applyCustomRange}
                className="px-2.5 py-1.5 rounded-md text-xs font-semibold bg-brand text-brand-foreground hover:bg-brand-hover transition cursor-pointer"
              >
                Áp dụng
              </button>
            </div>
            {dateError && <span className="text-xs text-red-600">{dateError}</span>}
          </div>
        )}

        <MultiSelect
          label="Hệ thống"
          options={SYSTEMS.map((c) => ({ value: c, label: c }))}
          selected={filter.system_codes ?? []}
          onChange={(next) => onChange({ system_codes: next.length ? next : undefined, offset: 0 })}
        />

        <select
          value={filter.actor_type ?? ''}
          onChange={(e) => setActor((e.target.value || undefined) as AuditActorType | undefined)}
          className={selectCls}
          aria-label="Người thực hiện"
        >
          <option value="">Người thực hiện: Tất cả</option>
          <option value="USER">Chuyên viên</option>
          <option value="AGENT">Trợ lý AI</option>
        </select>

        {actorType !== 'AGENT' && (
          <select
            value={filter.user_id ?? ''}
            onChange={(e) => onChange({ user_id: e.target.value || undefined, offset: 0 })}
            className={`${selectCls} max-w-44`}
            aria-label="Chuyên viên"
          >
            <option value="">Tất cả chuyên viên</option>
            {users.map((u) => (
              <option key={u.user_id} value={u.user_id}>{u.username}</option>
            ))}
          </select>
        )}

        <MultiSelect
          label="Trạng thái"
          options={STATUSES}
          selected={filter.statuses ?? []}
          onChange={(next) =>
            onChange({ statuses: next.length ? (next as AuditResponseStatus[]) : undefined, offset: 0 })
          }
        />

        <input
          type="text"
          value={lookupInput}
          onChange={(e) => handleLookup(e.target.value)}
          placeholder="Mã tra cứu: CMND, MST, số tài khoản..."
          className="flex-1 min-w-52 px-3 py-1.5 rounded-lg bg-surface-elevated border border-line text-sm text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-brand/20 focus:border-brand transition"
        />

        <button
          type="button"
          onClick={() => setAdvanced((v) => !v)}
          className="inline-flex items-center gap-1 text-xs text-muted hover:text-heading transition cursor-pointer"
        >
          {advanced ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
          Nâng cao
        </button>
      </div>

      {advanced && (
        <div className="flex gap-2 items-center">
          <input
            type="text"
            value={runIdInput}
            onChange={(e) => setRunIdInput(e.target.value)}
            placeholder="Mã phiên xử lý: xxxxxxxx-xxxx-..."
            className="w-96 max-w-full px-3 py-1.5 rounded-lg bg-surface-elevated border border-line text-sm font-mono text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-brand/20 focus:border-brand transition"
          />
          <button
            type="button"
            onClick={applyRunId}
            className="px-3 py-1.5 rounded-md text-xs font-semibold bg-brand text-brand-foreground hover:bg-brand-hover transition cursor-pointer"
          >
            Lọc
          </button>
          {filter.run_id && (
            <button
              type="button"
              onClick={() => { setRunIdInput(''); onChange({ run_id: undefined, offset: 0 }) }}
              className="px-3 py-1.5 rounded-md text-xs border border-line text-muted hover:text-heading hover:bg-surface transition cursor-pointer"
            >
              Xóa mã phiên
            </button>
          )}
        </div>
      )}
      {/* Active filter chips */}
      {hasActiveFilters && (
        <div className="flex flex-wrap gap-2 items-center border-t border-line pt-2">
          <span className="text-xs text-muted">Đang lọc:</span>

          {filter.system_codes?.map((c) => (
            <Chip key={c} label={c} onRemove={() => {
              const next = (filter.system_codes ?? []).filter((x) => x !== c)
              onChange({ system_codes: next.length ? next : undefined, offset: 0 })
            }} />
          ))}

          {filter.actor_type && (
            <Chip
              label={filter.actor_type === 'USER' ? 'Chuyên viên' : 'Trợ lý AI'}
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
            <Chip label={`Mã phiên: …${filter.run_id.slice(-8)}`} onRemove={() => { setRunIdInput(''); onChange({ run_id: undefined, offset: 0 }) }} />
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

// ─── MultiSelect dropdown ─────────────────────────────────────────────────────

function MultiSelect({
  label,
  options,
  selected,
  onChange,
}: {
  label: string
  options: { value: string; label: string }[]
  selected: string[]
  onChange: (next: string[]) => void
}) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    function onDoc(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', onDoc)
    return () => document.removeEventListener('mousedown', onDoc)
  }, [open])

  const summary =
    selected.length === 0
      ? 'Tất cả'
      : selected.length === 1
        ? (options.find((o) => o.value === selected[0])?.label ?? selected[0])
        : `${selected.length} đã chọn`

  function toggle(v: string) {
    onChange(selected.includes(v) ? selected.filter((x) => x !== v) : [...selected, v])
  }

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md bg-page border border-line text-sm text-heading hover:bg-surface transition cursor-pointer"
      >
        <span className="text-muted">{label}:</span>
        <span className={selected.length ? 'font-medium text-brand' : ''}>{summary}</span>
        <ChevronDown className="w-3.5 h-3.5 text-muted" />
      </button>
      {open && (
        <div className="absolute z-20 mt-1 min-w-full w-44 rounded-lg border border-line bg-page shadow-lg p-1">
          {options.map((o) => (
            <label
              key={o.value}
              className="flex items-center gap-2 px-2 py-1.5 rounded-md text-sm text-body hover:bg-surface cursor-pointer"
            >
              <input
                type="checkbox"
                checked={selected.includes(o.value)}
                onChange={() => toggle(o.value)}
                className="accent-[var(--color-brand,#111)]"
              />
              {o.label}
            </label>
          ))}
          {selected.length > 0 && (
            <button
              type="button"
              onClick={() => onChange([])}
              className="w-full text-left px-2 py-1.5 text-xs text-muted hover:text-heading cursor-pointer"
            >
              Bỏ chọn
            </button>
          )}
        </div>
      )}
    </div>
  )
}