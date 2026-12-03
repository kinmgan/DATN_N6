/**
 * AdminDashboardPage — "Situational Awareness Dashboard"
 *
 * Layout gọn, vừa 1 màn hình (không cuộn trang trên desktop):
 *   HEADER → 1 dòng
 *   KPI    → 4 thẻ nhỏ
 *   GRID   → 3 cột x 2 hàng: Hồ sơ (2 cột) | Cần xử lý
 *                            Audit | Feedback AI | Sức khỏe hệ thống
 */
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import { Activity, Database, FileText, LogOut, ShieldAlert, User, Users } from 'lucide-react'

import { useAuthStore } from '@/stores/auth.store'
import { applicationsService, type CreditApplicationListItem } from '@/services/applicationsService'
import { usersService } from '@/services/usersService'
import { knowledgeService, type KnowledgeDocumentListResponse } from '@/services/knowledgeService'
import { auditService } from '@/services/auditService'
import type { AuditLogListResponse, FeedbackSummary } from '@shared/index'

import { KpiCard } from './components/KpiCard'
import { ActionRequiredPanel } from './components/ActionRequiredPanel'
import { FeedbackQualityPanel } from './components/FeedbackQualityPanel'
import { RecentApplicationsTable } from './components/RecentApplicationsTable'
import { RecentAuditTable } from './components/RecentAuditTable'
import { SystemHealthPanel } from './components/SystemHealthPanel'

// ─── State shape ─────────────────────────────────────────────────────────────

interface KpiState {
  totalApplications: number | null
  totalAnalysts: number | null
  totalKbDocs: number | null
  totalAuditToday: number | null
  loading: boolean
}

interface ActionState {
  pendingApps: CreditApplicationListItem[]
  pendingTotal: number
  failedWorkspacesCount: number
  loadingPending: boolean
  loadingPipeline: boolean
}

interface RecentState {
  recentApps: CreditApplicationListItem[]
  recentAudit: AuditLogListResponse | null
  loadingApps: boolean
  loadingAudit: boolean
}

interface HealthState {
  processingApps: CreditApplicationListItem[]
  loadingProcessing: boolean
  kbData: KnowledgeDocumentListResponse | null
  loadingKb: boolean
}

interface FeedbackState {
  summary: FeedbackSummary | null
  loading: boolean
}

// ─── Component ───────────────────────────────────────────────────────────────

export default function AdminDashboardPage() {
  const navigate = useNavigate()
  const { user, logout } = useAuthStore()

  // KPI state
  const [kpi, setKpi] = useState<KpiState>({
    totalApplications: null,
    totalAnalysts: null,
    totalKbDocs: null,
    totalAuditToday: null,
    loading: true,
  })

  // Action Required state
  const [action, setAction] = useState<ActionState>({
    pendingApps: [],
    pendingTotal: 0,
    failedWorkspacesCount: 0,
    loadingPending: true,
    loadingPipeline: true,
  })

  // Recent Activity state
  const [recent, setRecent] = useState<RecentState>({
    recentApps: [],
    recentAudit: null,
    loadingApps: true,
    loadingAudit: true,
  })

  // System Health state
  const [health, setHealth] = useState<HealthState>({
    processingApps: [],
    loadingProcessing: true,
    kbData: null,
    loadingKb: true,
  })

  // Feedback Quality state
  const [feedback, setFeedback] = useState<FeedbackState>({
    summary: null,
    loading: true,
  })

  // ── Fetch tất cả dữ liệu song song ────────────────────────────────────────
  useEffect(() => {
    // Zone A — KPI (Promise.all cho 1 round trip)
    Promise.all([
      applicationsService.list({ limit: 1 }),
      usersService.list({ role: 'ANALYST', limit: 1 }),
      knowledgeService.listDocuments({ limit: 1 }),
      auditService.listLogs({ limit: 1 }),
    ])
      .then(([apps, analysts, kb, audit]) => {
        setKpi({
          totalApplications: apps.total,
          totalAnalysts: analysts.total,
          totalKbDocs: kb.total,
          totalAuditToday: audit.total,
          loading: false,
        })
      })
      .catch(() => {
        setKpi((prev) => ({ ...prev, loading: false }))
      })

    // Zone B — Hồ sơ chờ (ONBOARDED)
    applicationsService.list({ status: 'ONBOARDED', limit: 5 })
      .then((res) => {
        setAction((prev) => ({
          ...prev,
          pendingApps: res.items,
          pendingTotal: res.total,
          loadingPending: false,
        }))
      })
      .catch(() => {
        setAction((prev) => ({ ...prev, loadingPending: false }))
      })

    // Zone B — Pipeline health (IN_PROCESSING)
    applicationsService.list({ status: 'IN_PROCESSING', limit: 20 })
      .then((res) => {
        const failedCount = res.items.filter(
          (a) => (a.failed_documents ?? 0) > 0
        ).length
        setAction((prev) => ({
          ...prev,
          failedWorkspacesCount: failedCount,
          loadingPipeline: false,
        }))
        // Dùng lại data này cho Zone D luôn
        setHealth((prev) => ({
          ...prev,
          processingApps: res.items,
          loadingProcessing: false,
        }))
      })
      .catch(() => {
        setAction((prev) => ({ ...prev, loadingPipeline: false }))
        setHealth((prev) => ({ ...prev, loadingProcessing: false }))
      })

    // Zone C — Recent Applications (top 5)
    applicationsService.list({ limit: 5 })
      .then((res) => {
        setRecent((prev) => ({ ...prev, recentApps: res.items, loadingApps: false }))
      })
      .catch(() => {
        setRecent((prev) => ({ ...prev, loadingApps: false }))
      })

    // Zone C — Recent Audit (top 5)
    auditService.listLogs({ limit: 5 })
      .then((res) => {
        setRecent((prev) => ({ ...prev, recentAudit: res, loadingAudit: false }))
      })
      .catch(() => {
        setRecent((prev) => ({ ...prev, loadingAudit: false }))
      })

    // Zone D — KB Health
    knowledgeService.listDocuments({ limit: 5, active_only: true })
      .then((res) => {
        setHealth((prev) => ({ ...prev, kbData: res, loadingKb: false }))
      })
      .catch(() => {
        setHealth((prev) => ({ ...prev, loadingKb: false }))
      })

    // Zone E — AI Feedback Quality
    auditService.getFeedbackSummary()
      .then((res) => {
        setFeedback({ summary: res, loading: false })
      })
      .catch(() => {
        setFeedback((prev) => ({ ...prev, loading: false }))
      })
  }, [])

  function handleLogout() {
    logout()
    navigate('/login', { replace: true })
  }

  const now = new Date().toLocaleString('vi-VN', {
    weekday: 'long',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })

  return (
    <div className="text-body flex flex-col gap-3 lg:h-[calc(100vh-4rem)] lg:min-h-[640px]">

      {/* ── HEADER (gọn 1 dòng) ───────────────────────────────────────── */}
      <header className="bg-gradient-to-r from-blue-50 via-white to-white border border-blue-100 shadow-sm rounded-xl px-4 py-2.5 flex items-center justify-between gap-4 shrink-0">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <h1 className="text-lg font-bold font-heading text-heading truncate">
              Trung tâm Quản trị &amp; Giám sát
            </h1>
            <span className="hidden md:inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-blue-600 text-white">
              <ShieldAlert className="w-3 h-3" />
              ADMIN
            </span>
          </div>
          <p className="text-xs text-muted truncate">
            Xin chào, <strong className="text-heading">{user?.username ?? 'Admin'}</strong> · {now}
          </p>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {user && (
            <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-lg bg-white text-xs border border-slate-200">
              <User className="w-3.5 h-3.5 text-blue-600" />
              <span className="text-heading font-semibold">{user.username}</span>
              <span className="text-muted">{user.email}</span>
            </div>
          )}
          <button
            type="button"
            onClick={handleLogout}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-white text-body border border-slate-200 hover:bg-slate-50 hover:text-heading transition-colors cursor-pointer"
          >
            <LogOut className="w-3.5 h-3.5" />
            Đăng xuất
          </button>
        </div>
      </header>

      {/* ── KPI ROW ───────────────────────────────────────────────────── */}
      <section className="grid grid-cols-2 lg:grid-cols-4 gap-3 shrink-0">
        <KpiCard
          icon={FileText}
          label="Hồ sơ vay"
          value={kpi.totalApplications}
          sublabel="Tổng hồ sơ trong hệ thống"
          linkTo="/applications"
          colorClass="text-blue-600"
          iconBg="bg-blue-100 text-blue-600"
          loading={kpi.loading}
        />
        <KpiCard
          icon={Users}
          label="Chuyên viên"
          value={kpi.totalAnalysts}
          sublabel="Chuyên viên thẩm định"
          linkTo="/users"
          colorClass="text-green-600"
          iconBg="bg-green-100 text-green-600"
          loading={kpi.loading}
        />
        <KpiCard
          icon={Database}
          label="Văn bản pháp lý"
          value={kpi.totalKbDocs}
          sublabel="Kho tri thức quy định"
          linkTo="/knowledge"
          colorClass="text-purple-600"
          iconBg="bg-purple-100 text-purple-600"
          loading={kpi.loading}
        />
        <KpiCard
          icon={Activity}
          label="Nhật ký tra cứu"
          value={kpi.totalAuditToday}
          sublabel="Lượt tra cứu nguồn ngoài"
          linkTo="/audit"
          colorClass="text-orange-600"
          iconBg="bg-orange-100 text-orange-600"
          loading={kpi.loading}
        />
      </section>

      {/* ── MAIN GRID: 3 cột x 2 hàng, vừa khít 1 màn hình ──────────── */}
      <section className="grid grid-cols-1 lg:grid-cols-3 lg:grid-rows-2 gap-3 flex-1 min-h-0">
        <div className="lg:col-span-2 min-h-[240px] lg:min-h-0">
          <RecentApplicationsTable items={recent.recentApps} loading={recent.loadingApps} />
        </div>
        <div className="min-h-[200px] lg:min-h-0">
          <ActionRequiredPanel
            pendingApps={action.pendingApps}
            pendingTotal={action.pendingTotal}
            failedWorkspacesCount={action.failedWorkspacesCount}
            loadingPending={action.loadingPending}
            loadingPipeline={action.loadingPipeline}
          />
        </div>
        <div className="min-h-[240px] lg:min-h-0">
          <RecentAuditTable data={recent.recentAudit} loading={recent.loadingAudit} />
        </div>
        <div className="min-h-[240px] lg:min-h-0">
          <FeedbackQualityPanel data={feedback.summary} loading={feedback.loading} />
        </div>
        <div className="min-h-[240px] lg:min-h-0">
          <SystemHealthPanel
            processingApps={health.processingApps}
            loadingProcessing={health.loadingProcessing}
            kbData={health.kbData}
            loadingKb={health.loadingKb}
          />
        </div>
      </section>
    </div>
  )
}
