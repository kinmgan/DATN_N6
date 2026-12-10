import { PublicClientApplication } from '@azure/msal-browser'

const clientId = (import.meta.env.VITE_MS_CLIENT_ID as string | undefined)?.trim() ?? ''
// `common`: cho cả tài khoản tổ chức lẫn cá nhân; backend mới là nơi giới hạn tenant được phép.
const authority =
  (import.meta.env.VITE_MS_AUTHORITY as string | undefined)?.trim() ||
  'https://login.microsoftonline.com/common'

/** Chỉ hiện nút "Đăng nhập bằng Microsoft" khi đã cấu hình VITE_MS_CLIENT_ID. */
export const isMicrosoftSsoConfigured = clientId !== ''

let appPromise: Promise<PublicClientApplication> | null = null

function getMsalApp(): Promise<PublicClientApplication> {
  if (!appPromise) {
    const app = new PublicClientApplication({
      auth: {
        clientId,
        authority,
        // Phải khai báo đúng URI này (loại SPA) trên Entra ID.
        redirectUri: `${window.location.origin}/redirect.html`,
      },
      cache: { cacheLocation: 'sessionStorage' },
    })
    appPromise = app.initialize().then(() => app)
  }
  return appPromise
}

/** Mở popup đăng nhập Microsoft và trả về id_token để gửi lên backend (backend tự kiểm tra). */
export async function acquireMicrosoftIdToken(): Promise<string> {
  const app = await getMsalApp()
  const result = await app.loginPopup({
    scopes: ['openid', 'profile', 'email'],
    prompt: 'select_account',
  })
  if (!result.idToken) throw new Error('Microsoft không trả về id_token')
  return result.idToken
}
