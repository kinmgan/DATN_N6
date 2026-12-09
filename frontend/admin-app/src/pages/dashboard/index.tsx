/**
 * AdminDashboardPage — "Situational Awareness Dashboard"
 *
 * Layout gọn, vừa 1 màn hình (không cuộn trang trên desktop):
 *   HEADER → 1 dòng
 *   KPI    → 4 thẻ nhỏ
 *   GRID   → 3 cột x 2 hàng: Hồ sơ (2 cột) | Cần xử lý
 *                            Audit | Hiệu năng AI | Sức khỏe hệ thống
 */
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import { Activity, Database, FileText, LogOut, User, Users } from 'lucide-react'

import { useAuthStore } from '@/stores/auth.store'
import { applicationsService, type CreditApplicationListItem } from '@/services/applicationsService'
import { usersService } from '@/services/usersService'
import { knowledgeService, type KnowledgeDocumentListResponse } from '@/services/knowledgeService'
import { auditService } from '@/services/auditService'
import type { AuditLogListResponse } from '@shared/index'

import { KpiCard } from './components/KpiCard'
import { ActionRequiredPanel } from './components/ActionRequiredPanel'
import { PerformanceMiniCard } from './components/PerformanceMiniCard'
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
    <div className="text-body flex flex-col gap-5 max-w-[1400px] mx-auto">

      {/* ── LỜI CHÀO ─────────────────────────────────────────────────── */}
      <header className="bg-gradient-to-r from-[#f4f9f7] to-[#e7f1ee] border border-[#d3e4df] rounded-2xl px-6 py-5 flex flex-wrap items-center justify-between gap-4">
        <div className="min-w-0">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted">Vận hành</p>
          <h1 className="text-2xl font-semibold font-heading text-heading mt-0.5">
            Xin chào, {user?.username ?? 'Admin'}
          </h1>
          <p className="text-sm text-body mt-1">
            Trung tâm Quản trị &amp; Giám sát · {now}
          </p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {user && (
            <span className="hidden sm:inline-flex items-center gap-2 px-3 py-2 rounded-xl bg-surface-elevated/90 text-xs border border-[#d3e4df]">
              <User className="w-3.5 h-3.5 text-brand" />
              <span className="text-heading font-semibold">{user.username}</span>
              <span className="text-muted">{user.email}</span>
            </span>
          )}
          <button
            type="button"
            onClick={handleLogout}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium bg-surface-elevated/90 text-heading border border-[#d3e4df] hover:bg-surface-elevated transition-colors cursor-pointer"
          >
            <LogOut className="w-3.5 h-3.5" />
            Đăng xuất
          </button>
        </div>
      </header>

      {/* ── KPI ──────────────────────────────────────────────────────── */}
      <section className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard icon={FileText} label="Hồ sơ vay" value={kpi.totalApplications} sublabel="Tổng hồ sơ trong hệ thống" linkTo="/applications" chipClass="bg-sunshine/50 text-heading" loading={kpi.loading} />
        <KpiCard icon={Users} label="Chuyên viên" value={kpi.totalAnalysts} sublabel="Chuyên viên thẩm định" linkTo="/users" chipClass="bg-sage/40 text-brand" loading={kpi.loading} />
        <KpiCard icon={Database} label="Văn bản pháp lý" value={kpi.totalKbDocs} sublabel="Kho tri thức quy định" linkTo="/knowledge" chipClass="bg-lime/50 text-brand" loading={kpi.loading} />
        <KpiCard icon={Activity} label="Nhật ký tra cứu" value={kpi.totalAuditToday} sublabel="Lượt tra cứu nguồn ngoài" linkTo="/audit" chipClass="bg-brand text-brand-foreground" loading={kpi.loading} />
      </section>

      {/* ── HÀNG 1: Hồ sơ mới nhất | Cần xử lý ───────────────────────── */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2">
          <RecentApplicationsTable items={recent.recentApps} loading={recent.loadingApps} />
        </div>
        <ActionRequiredPanel
          pendingApps={action.pendingApps}
          pendingTotal={action.pendingTotal}
          failedWorkspacesCount={action.failedWorkspacesCount}
          loadingPending={action.loadingPending}
          loadingPipeline={action.loadingPipeline}
        />
      </section>

      {/* ── HÀNG 2: Hiệu năng AI | Sức khỏe hệ thống | Tra cứu ───────── */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <PerformanceMiniCard />
        <SystemHealthPanel
          processingApps={health.processingApps}
          loadingProcessing={health.loadingProcessing}
          kbData={health.kbData}
          loadingKb={health.loadingKb}
        />
        <RecentAuditTable data={recent.recentAudit} loading={recent.loadingAudit} />
      </section>
    </div>
  )
}
