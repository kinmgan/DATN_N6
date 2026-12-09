import { AlertCircle, Eye, EyeOff, Loader2 } from 'lucide-react'
import { type FormEvent, useState } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { getErrorMessage } from '@/lib/api-client'
import { acquireMicrosoftIdToken, isMicrosoftSsoConfigured } from '@/lib/msal'
import { useAuthStore } from '@/stores/auth.store'

const ADMIN_LOGIN_BANNER_URL =
  'https://pub-14543dd8ec2f4f2d81055e54858046b9.r2.dev/login-admin.jpg'

export default function AdminLoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const { login, loginWithMicrosoft, isLoading } = useAuthStore()

  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [ssoPending, setSsoPending] = useState(false)

  const redirectTo =
    (location.state as { from?: { pathname?: string } } | null)?.from?.pathname || '/dashboard'

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setErrorMessage(null)

    const trimmedUsername = username.trim()
    if (!trimmedUsername || !password) {
      setErrorMessage('Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu')
      return
    }

    try {
      await login({ username: trimmedUsername, password })
      navigate(redirectTo, { replace: true })
    } catch (error) {
      setErrorMessage(getErrorMessage(error, 'Đăng nhập thất bại, vui lòng thử lại'))
    }
  }

  async function handleMicrosoftLogin() {
    setErrorMessage(null)
    setSsoPending(true)
    try {
      const idToken = await acquireMicrosoftIdToken()
      await loginWithMicrosoft(idToken)
      navigate(redirectTo, { replace: true })
    } catch (error) {
      // Người dùng tự đóng popup: không coi là lỗi.
      if ((error as { errorCode?: string }).errorCode === 'user_cancelled') return
      setErrorMessage(getErrorMessage(error, 'Đăng nhập Microsoft thất bại, vui lòng thử lại'))
    } finally {
      setSsoPending(false)
    }
  }

  return (
    <div className="min-h-screen lg:h-screen lg:overflow-hidden w-full grid grid-cols-1 lg:grid-cols-2 bg-page">
      {/* Nửa trái (1/2 màn hình): Ảnh minh họa */}
      <div className="hidden lg:block relative h-full overflow-hidden bg-surface">
        <img
          src={ADMIN_LOGIN_BANNER_URL}
          alt="Cổng Quản trị viên"
          className="absolute inset-0 h-full w-full object-cover"
        />
        <div className="absolute inset-0 bg-black/25" />
        <div className="absolute top-8 left-8">
          <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold tracking-wide uppercase bg-surface-elevated/90 text-heading shadow-xs">
            Admin Portal
          </span>
        </div>
      </div>

      {/* Nửa phải (1/2 màn hình): Form đăng nhập (sử dụng toàn bộ Design Token từ src/index.css) */}
      <div className="flex items-center justify-center h-full overflow-y-auto px-8 py-12 sm:px-16 lg:px-24 bg-page">
        <div className="w-full max-w-md space-y-10">
          <div className="space-y-2.5">
            <h1 className="text-3xl sm:text-4xl font-bold tracking-tight font-heading text-heading">
              Đăng nhập để khám phá
            </h1>
            <p className="text-sm text-muted">
              Nhập vào thông tin của bạn (Cổng Quản trị viên hệ thống)
            </p>
          </div>

          {errorMessage && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
            >
              <AlertCircle className="w-4 h-4 mt-0.5 shrink-0 text-red-600" />
              <span>{errorMessage}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-8" noValidate>
            <div className="space-y-6">
              <div>
                <label htmlFor="admin-username" className="sr-only">
                  Tên đăng nhập
                </label>
                <input
                  id="admin-username"
                  name="username"
                  type="text"
                  autoComplete="username"
                  disabled={isLoading}
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Tên đăng nhập Quản trị viên"
                  className="w-full bg-transparent border-0 border-b border-line focus:border-heading py-3 text-sm text-heading placeholder:text-muted focus:outline-none transition-colors"
                />
              </div>

              <div className="relative">
                <label htmlFor="admin-password" className="sr-only">
                  Mật khẩu
                </label>
                <input
                  id="admin-password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  disabled={isLoading}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Mật khẩu"
                  className="w-full bg-transparent border-0 border-b border-line focus:border-heading py-3 pr-10 text-sm text-heading placeholder:text-muted focus:outline-none transition-colors"
                />
                <button
                  type="button"
                  tabIndex={-1}
                  onClick={() => setShowPassword((prev) => !prev)}
                  className="absolute right-1 top-1/2 -translate-y-1/2 p-1.5 text-muted hover:text-heading"
                  aria-label={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <div className="flex items-center justify-between pt-2">
              <button
                type="submit"
                disabled={isLoading}
                className="inline-flex items-center justify-center gap-2 min-w-40 px-8 py-3 rounded-sm text-sm font-medium bg-brand hover:bg-brand-hover text-brand-foreground transition-colors disabled:opacity-60 cursor-pointer"
              >
                {isLoading && <Loader2 className="w-4 h-4 animate-spin" />}
                <span>{isLoading ? 'Đang xử lý...' : 'Đăng nhập'}</span>
              </button>

              <span className="text-sm text-brand hover:underline">Quên mật khẩu?</span>
            </div>
          </form>

          {isMicrosoftSsoConfigured && (
            <div className="space-y-4">
              <div className="flex items-center gap-3 text-xs text-muted">
                <span className="h-px flex-1 bg-line" />
                <span>hoặc</span>
                <span className="h-px flex-1 bg-line" />
              </div>
              <button
                type="button"
                onClick={handleMicrosoftLogin}
                disabled={isLoading || ssoPending}
                className="w-full inline-flex items-center justify-center gap-3 px-8 py-3 rounded-sm text-sm font-medium border border-line text-heading hover:bg-surface transition-colors disabled:opacity-60 cursor-pointer"
              >
                {ssoPending ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <svg className="w-4 h-4" viewBox="0 0 21 21" aria-hidden="true">
                    <rect x="1" y="1" width="9" height="9" fill="#f25022" />
                    <rect x="11" y="1" width="9" height="9" fill="#7fba00" />
                    <rect x="1" y="11" width="9" height="9" fill="#00a4ef" />
                    <rect x="11" y="11" width="9" height="9" fill="#ffb900" />
                  </svg>
                )}
                <span>{ssoPending ? 'Đang chờ Microsoft...' : 'Đăng nhập bằng Microsoft'}</span>
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
