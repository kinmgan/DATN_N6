import { ChatPromptBox } from '@/components/workspace/ChatPromptBox'

export default function WorkspacesIndexPage() {
  return (
    <div className="min-h-full flex flex-col items-center justify-center px-4 py-12">
      <div className="w-full max-w-2xl space-y-6 text-center">
        <div className="space-y-2.5">
          <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-heading">
            Hôm nay bạn dự định thẩm định hồ sơ nào?
          </h1>
          <p className="text-sm text-muted max-w-xl mx-auto leading-relaxed">
            Chọn một Không gian thẩm định (Workspace) ở bảng bên trái để tra cứu hồ sơ và trò
            chuyện với Trợ lý AI.
          </p>
        </div>

        <div className="text-left">
          <ChatPromptBox
            disabled
            placeholder="Chọn một Workspace ở bên trái để bắt đầu cuộc trò chuyện..."
          />
        </div>
      </div>

      {/* Bookmark Modal */}
      <BookmarkModal
        isOpen={isBookmarkOpen}
        onClose={() => setIsBookmarkOpen(false)}
        workspaceTitle={selectedWorkspace?.company_name}
      />
    </div>
  )
}
