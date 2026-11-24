/**
 * AdminDashboardPage — "Situational Awareness Dashboard"
 *
 * Layout 4 vùng:
 *   HEADER  → Greeting + trạng thái hệ thống
 *   Zone A  → 4 KPI Cards (data thực từ API)
 *   Zone B  → Action Required / Alert Panel
 *   Zone C  → Recent Activity (Hồ sơ + Audit)
 *   Zone D  → System Health (Document Pipeline + Knowledge Base)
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
    <div className="min-h-screen bg-page text-body p-6">
      <div className="max-w-7xl mx-auto space-y-6">

        {/* ── HEADER ──────────────────────────────────────────────────── */}
        <header className="bg-surface border border-line rounded-xl p-6 flex items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-brand/10 text-brand border border-brand/30">
                <ShieldAlert className="w-3.5 h-3.5" />
                ADMIN PORTAL
              </span>
              <span className="text-xs text-muted">{now}</span>
            </div>
            <h1 className="text-2xl font-bold font-heading text-heading mt-2">
              Trung tâm Quản trị & Giám sát
            </h1>
            <p className="text-sm text-muted mt-0.5">
              Xin chào, <strong className="text-heading">{user?.username ?? 'Admin'}</strong>
              {' '}— Dưới đây là tổng quan hệ thống hiện tại.
            </p>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            {user && (
              <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-lg bg-page text-body text-xs font-medium border border-line">
                <User className="w-3.5 h-3.5 text-brand" />
                <span className="text-heading font-semibold">{user.username}</span>
                <span className="text-muted">•</span>
                <span className="text-muted">{user.email}</span>
              </div>
            )}
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-sm font-medium bg-page text-body border border-line hover:bg-surface hover:text-heading transition-colors cursor-pointer"
            >
              <LogOut className="w-4 h-4" />
              <span>Đăng xuất</span>
            </button>
          </div>
        </header>

        {/* ── ZONE A — KPI Cards ────────────────────────────────────── */}
        <section>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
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
              sublabel="Tổng tài khoản Analyst"
              linkTo="/users"
              colorClass="text-green-600"
              iconBg="bg-green-100 text-green-600"
              loading={kpi.loading}
            />
            <KpiCard
              icon={Database}
              label="Văn bản KB"
              value={kpi.totalKbDocs}
              sublabel="Tài liệu trong Knowledge Base"
              linkTo="/knowledge"
              colorClass="text-purple-600"
              iconBg="bg-purple-100 text-purple-600"
              loading={kpi.loading}
            />
            <KpiCard
              icon={Activity}
              label="Audit Log"
              value={kpi.totalAuditToday}
              sublabel="Tổng lượt truy vấn nguồn ngoài"
              linkTo="/audit"
              colorClass="text-orange-600"
              iconBg="bg-orange-100 text-orange-600"
              loading={kpi.loading}
            />
          </div>
        </section>

        {/* ── ZONE B — Action Required ──────────────────────────────── */}
        <section>
          <h2 className="text-xs font-semibold text-muted uppercase tracking-wider mb-3">
            Cần xử lý
          </h2>
          <ActionRequiredPanel
            pendingApps={action.pendingApps}
            pendingTotal={action.pendingTotal}
            failedWorkspacesCount={action.failedWorkspacesCount}
            loadingPending={action.loadingPending}
            loadingPipeline={action.loadingPipeline}
          />
        </section>

        {/* ── ZONE — AI Feedback Quality ────────────────────────────── */}
        <section>
          <h2 className="text-xs font-semibold text-muted uppercase tracking-wider mb-3">
            Chất lượng phản hồi AI (Feedback chuyên viên)
          </h2>
          <FeedbackQualityPanel
            data={feedback.summary}
            loading={feedback.loading}
          />
        </section>

        {/* ── ZONE C — Recent Activity ──────────────────────────────── */}
        <section>
          <h2 className="text-xs font-semibold text-muted uppercase tracking-wider mb-3">
            Hoạt động gần đây
          </h2>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <RecentApplicationsTable
              items={recent.recentApps}
              loading={recent.loadingApps}
            />
            <RecentAuditTable
              data={recent.recentAudit}
              loading={recent.loadingAudit}
            />
          </div>
        </section>

        {/* ── ZONE D — System Health ────────────────────────────────── */}
        <section>
          <h2 className="text-xs font-semibold text-muted uppercase tracking-wider mb-3">
            Sức khỏe hệ thống
          </h2>
          <SystemHealthPanel
            processingApps={health.processingApps}
            loadingProcessing={health.loadingProcessing}
            kbData={health.kbData}
            loadingKb={health.loadingKb}
          />
        </section>

      </div>
    </div>
  )
}
