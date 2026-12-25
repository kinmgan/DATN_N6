import type { EnrichedCitationOut, AppraisalFieldView, AppraisalSectionView } from '@shared/index'
import { createContext, useContext } from 'react'

export interface AppraisalContextValue {
  workspaceId: string
  readOnly: boolean
  sections: Record<string, AppraisalSectionView>
  hasConclusion: boolean
  isBusy: (sectionId: string) => boolean
  onRegenerate: (section: AppraisalSectionView) => void
  onDisableField: (section: AppraisalSectionView, field: AppraisalFieldView) => void
  onEnableField: (field: AppraisalFieldView) => void
  onSelectCitation: (citation: EnrichedCitationOut) => void
  onWriteConclusion: (sectionId: string) => void
  onScrollToConclusion: () => void
}

export const AppraisalContext = createContext<AppraisalContextValue | null>(null)

export function useAppraisalContext(): AppraisalContextValue {
  const value = useContext(AppraisalContext)
  if (!value) throw new Error('useAppraisalContext phải nằm trong AppraisalContext.Provider')
  return value
}
