// Trang trung gian cho cửa sổ popup đăng nhập Microsoft (SSO): chuyển kết quả về cửa sổ chính rồi tự đóng.
import { broadcastResponseToMainFrame } from '@azure/msal-browser/redirect-bridge'

broadcastResponseToMainFrame().catch(() => window.close())
