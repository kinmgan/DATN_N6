import {
  AlertTriangle,
  Banknote,
  Briefcase,
  Building2,
  CalendarDays,
  FileText,
  History,
  Home,
  Info,
  type LucideIcon,
  ShieldCheck,
  TrendingUp,
  User,
  Users,
  Wallet,
} from 'lucide-react'
import type { OverviewIconKey, SectionStyle, SectionWidth } from '@shared/index'

/** Phải khớp key với user-app/src/components/overview/iconMap.ts */
export const ICON_COMPONENTS: Record<OverviewIconKey, LucideIcon> = {
  user: User,
  users: Users,
  wallet: Wallet,
  banknote: Banknote,
  'trending-up': TrendingUp,
  home: Home,
  building: Building2,
  history: History,
  alert: AlertTriangle,
  shield: ShieldCheck,
  'file-text': FileText,
  briefcase: Briefcase,
  calendar: CalendarDays,
  info: Info,
}

export const ICON_LABELS: Record<OverviewIconKey, string> = {
  user: 'Cá nhân',
  users: 'Nhiều người',
  wallet: 'Ví / phương án vay',
  banknote: 'Tiền',
  'trending-up': 'Thu nhập / xu hướng',
  home: 'Nhà / tài sản',
  building: 'Tổ chức / công ty',
  history: 'Lịch sử',
  alert: 'Cảnh báo',
  shield: 'Bảo đảm',
  'file-text': 'Tài liệu',
  briefcase: 'Nghề nghiệp',
  calendar: 'Thời gian',
  info: 'Thông tin',
}

export const WIDTH_LABELS: Record<SectionWidth, string> = {
  FULL: 'Toàn chiều rộng',
  HALF: 'Nửa chiều rộng',
}

export const STYLE_LABELS: Record<SectionStyle, string> = {
  DEFAULT: 'Mặc định',
  HIGHLIGHT: 'Nhấn mạnh',
  WARNING: 'Cảnh báo',
}
