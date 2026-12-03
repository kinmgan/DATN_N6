/**
 * AuditLogDetailDrawer — Drawer chi tiết 1 bản ghi nhật ký kiểm toán.
 *
 * 3 khối:
 *  1. Ai / Khi nào / Ở đâu
 *  2. Liên kết truy vết (run_id copy nếu AI; link hồ sơ nếu user)
 *  3. Payload: tóm tắt stats → nút bật Raw JSON (viewer read-only + Copy)
 *
 * Không có nút sửa/xóa.
 * Gọi auditService.getDetail(record_id) khi mở.
 */

import { useEffect, useState } from 'react'
import {
  Check, ChevronDown, ChevronUp, Copy, ExternalLink,
  Loader2, User, X,
} from 'lucide-react'
import type { AuditLogDetail, AuditLogItem } from '@shared/index'
import { auditService } from '@/services/auditService'
import { getErrorMessage } from '@/lib/api-client'
import { ActorBadge, StatusBadge, SystemBadge } from './AuditStatusBadge'

// ─── Helpers ──────────────────────────────────────────────────────────────────

function formatFull(iso: string): string {
  try {
    return new Intl.DateTimeFormat('vi-VN', {
      weekday: 'long', day: '2-digit', month: '2-digit', year: 'numeric',
      hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false,
    }).format(new Date(iso))
  } catch {
    return iso
  }
}

function CopyButton({ text, label = 'Copy' }: { text: string; label?: string }) {
  const [copied, setCopied] = useState(false)
  return (
    <button
      type="button"
      onClick={() =>
        void navigator.clipboard.writeText(text).then(() => {
          setCopied(true)
          setTimeout(() => setCopied(false), 1500)
        })
      }
      className="inline-flex items-center gap-1 text-xs text-muted hover:text-heading transition cursor-pointer"
    >
      {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
      {copied ? 'Đã copy' : label}
    </button>
  )
}

// ─── Section wrapper ──────────────────────────────────────────────────────────

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="border border-line rounded-xl overflow-hidden">
      <div className="bg-surface px-4 py-2.5 border-b border-line">
        <h3 className="text-xs font-semibold text-heading uppercase tracking-wide">{title}</h3>
      </div>
      <div className="p-4 space-y-2.5">{children}</div>
    </div>
  )
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-start gap-2">
      <span className="text-xs text-muted w-32 shrink-0 mt-0.5">{label}</span>
      <div className="flex-1 text-sm text-heading">{children}</div>
    </div>
  )
}

// ─── Main ─────────────────────────────────────────────────────────────────────

interface Props {
  item: AuditLogItem | null   // null = đóng drawer
  onClose: () => void
}

export function AuditLogDetailDrawer({ item, onClose }: Props) {
  const [detail, setDetail] = useState<AuditLogDetail | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [showRaw, setShowRaw] = useState(false)
  const [rawCopied, setRawCopied] = useState(false)

  // Reset & fetch khi item thay đổi
  useEffect(() => {
    if (!item) { setDetail(null); return }
    setDetail(null)
    setError(null)
    setShowRaw(false)
    setLoading(true)
    auditService
      .getDetail(item.record_id)
      .then(setDetail)
      .catch((e: unknown) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false))
  }, [item?.record_id])

  if (!item) return null

  const rawJson = detail?.response_result !== undefined
    ? JSON.stringify(detail.response_result, null, 2)
    : null

  function handleRawCopy() {
    if (!rawJson) return
    void navigator.clipboard.writeText(rawJson).then(() => {
      setRawCopied(true)
      setTimeout(() => setRawCopied(false), 1500)
    })
  }

  return (
    <>
      {/* Overlay */}
      <div
        className="fixed inset-0 z-40 bg-black/40 backdrop-blur-xs"
        onClick={onClose}
      />

      {/* Drawer */}
      <div className="fixed right-0 top-0 bottom-0 z-50 w-full max-w-xl bg-page border-l border-line shadow-2xl flex flex-col overflow-hidden">

        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-line bg-surface shrink-0">
          <div className="flex items-center gap-2">
            <h2 className="text-base font-semibold font-heading text-heading">Chi tiết nhật ký</h2>
            <StatusBadge status={item.response_status as Parameters<typeof StatusBadge>[0]['status']} />
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-muted hover:text-heading transition cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-4">

          {/* ── Khối 1: Ai / Khi nào / Ở đâu ─────────────────────────── */}
          <Section title="Ai · Khi nào · Ở đâu">
            <Row label="Hệ thống">
              <div className="flex items-center gap-2">
                <SystemBadge systemCode={item.system_code} />
                <span className="text-xs text-muted">{item.system_name}</span>
              </div>
            </Row>
            <Row label="Thời gian">{formatFull(item.queried_at)}</Row>
            <Row label="Chủ thể">
              <ActorBadge
                actorType={item.actor_type}
                user={item.user}
                runId={item.run_id}
              />
            </Row>
            {item.actor_type === 'USER' && item.user && (
              <Row label="Tài khoản">
                <div className="flex items-center gap-1.5">
                  <User className="w-3.5 h-3.5 text-muted" />
                  <span className="font-medium">{item.user.username}</span>
                  {item.user.full_name && (
                    <span className="text-muted text-xs">({item.user.full_name})</span>
                  )}
                </div>
              </Row>
            )}
            <Row label="Hồ sơ">
              <div>
                <div className="font-medium">{item.workspace.company_name}</div>
                <div className="text-xs text-muted font-mono mt-0.5">MST: {item.workspace.tax_code}</div>
              </div>
            </Row>
          </Section>

          {/* ── Khối 2: Liên kết truy vết ─────────────────────────────── */}
          <Section title="Liên kết truy vết">
            <Row label="Mã tra cứu">
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs">{item.lookup_key}</span>
                <CopyButton text={item.lookup_key} />
              </div>
            </Row>
            {item.start_date && (
              <Row label="Khoảng ngày">
                <span className="font-mono text-xs">{item.start_date} → {item.end_date ?? 'nay'}</span>
              </Row>
            )}

            {/* Trợ lý AI: mã phiên + câu hỏi */}
            {item.actor_type === 'AGENT' && item.run_id && (
              <>
                <Row label="Mã phiên xử lý">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs text-muted">{item.run_id}</span>
                    <CopyButton text={item.run_id} />
                  </div>
                </Row>
                {detail?.run_turn && (
                  <Row label="Câu hỏi chuyên viên">
                    <blockquote className="italic text-sm text-heading border-l-2 border-brand/40 pl-3">
                      {detail.run_turn}
                    </blockquote>
                  </Row>
                )}
              </>
            )}

            {/* User: link hồ sơ */}
            {item.actor_type === 'USER' && (
              <Row label="Hồ sơ vay">
                <a
                  href={`/applications?workspace_id=${item.workspace.workspace_id}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-brand hover:underline text-xs"
                >
                  <ExternalLink className="w-3.5 h-3.5" />
                  Xem hồ sơ #{item.workspace.application_id.slice(0, 8)}
                </a>
              </Row>
            )}
          </Section>

          {/* ── Khối 3: Kết quả tra cứu ───────────────────────────────── */}
          <Section title="Kết quả tra cứu">
            {loading && (
              <div className="flex items-center gap-2 text-muted text-sm py-4">
                <Loader2 className="w-4 h-4 animate-spin" />
                Đang tải chi tiết...
              </div>
            )}

            {error && (
              <div className="text-red-600 text-sm">{error}</div>
            )}

            {!loading && !error && detail && (
              <>
                {/* Tóm tắt */}
                <Row label="Trạng thái">
                  <StatusBadge status={detail.response_status as Parameters<typeof StatusBadge>[0]['status']} />
                </Row>

                {detail.response_result === null && (
                  <div className="p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-700 text-xs">
                    Dữ liệu chi tiết không khả dụng đầy đủ cho bản ghi này.
                  </div>
                )}

                {/* Nút bật dữ liệu chi tiết */}
                <div className="pt-1">
                  <button
                    type="button"
                    onClick={() => setShowRaw((v) => !v)}
                    className="inline-flex items-center gap-1.5 text-xs font-medium text-brand hover:text-brand-hover transition cursor-pointer"
                  >
                    {showRaw
                      ? <><ChevronUp className="w-3.5 h-3.5" /> Ẩn dữ liệu chi tiết</>
                      : <><ChevronDown className="w-3.5 h-3.5" /> Xem dữ liệu chi tiết</>
                    }
                  </button>

                  {showRaw && rawJson !== null && (
                    <div className="mt-2 relative">
                      <div className="absolute top-2 right-2 flex gap-2">
                        <button
                          type="button"
                          onClick={handleRawCopy}
                          className="inline-flex items-center gap-1 px-2 py-1 rounded bg-surface border border-line text-xs text-muted hover:text-heading transition cursor-pointer"
                        >
                          {rawCopied ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />}
                          {rawCopied ? 'Đã copy' : 'Copy'}
                        </button>
                      </div>
                      <pre className="bg-surface border border-line rounded-lg p-4 pt-8 text-xs font-mono text-heading overflow-x-auto max-h-96 overflow-y-auto whitespace-pre-wrap break-words">
                        {rawJson}
                      </pre>
                    </div>
                  )}

                  {showRaw && detail.response_result === null && (
                    <div className="mt-2 text-xs text-muted italic">
                      Không có dữ liệu chi tiết
                    </div>
                  )}
                </div>
              </>
            )}

            {!loading && !error && !detail && (
              <div className="text-xs text-muted">Chưa tải được chi tiết.</div>
            )}
          </Section>

        </div>

        {/* Footer */}
        <div className="shrink-0 px-6 py-3 border-t border-line bg-surface flex items-center justify-between">
          <span className="text-xs text-muted font-mono">
            ID: {item.record_id}
          </span>
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-lg text-sm font-medium border border-line bg-page text-heading hover:bg-surface transition cursor-pointer"
          >
            Đóng
          </button>
        </div>
      </div>
    </>
  )
}
