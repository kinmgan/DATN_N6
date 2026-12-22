/**
 * Reusable UI primitives – không phụ thuộc framework ngoài Tailwind
 */

import { Children, type ReactNode, isValidElement, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Check, ChevronDown, Loader2, X } from 'lucide-react'

// ─── Badge ────────────────────────────────────────────────────────────────────

type BadgeVariant = 'emerald' | 'red' | 'amber' | 'blue' | 'zinc'

const badgeClasses: Record<BadgeVariant, string> = {
  emerald: 'bg-[#ecfdf5] text-[#047857] border-[#bbf7d0]',
  red: 'bg-[#fff1f2] text-[#be123c] border-[#fecdd3]',
  amber: 'bg-[#fffbeb] text-[#b45309] border-[#fde68a]',
  blue: 'bg-[#f0f9ff] text-[#0369a1] border-[#bae6fd]',
  zinc: 'bg-[#f4f6f8] text-[#475569] border-[#dce3e8]',
}

const badgeDotClasses: Partial<Record<BadgeVariant, string>> = {
  emerald: 'bg-[#10b981]',
  red: 'bg-[#f43f5e]',
  amber: 'bg-[#f59e0b]',
  blue: 'bg-[#0ea5e9]',
}

export function Badge({
  variant = 'zinc',
  dot,
  children,
}: {
  variant?: BadgeVariant
  dot?: boolean
  children: ReactNode
}) {
  const dotClass = badgeDotClasses[variant]
  const showDot = dot ?? Boolean(dotClass)
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded border whitespace-nowrap text-xs font-medium ${badgeClasses[variant]}`}
    >
      {showDot && dotClass && <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${dotClass}`} />}
      {children}
    </span>
  )
}

// ─── Button ───────────────────────────────────────────────────────────────────

type ButtonVariant = 'primary' | 'danger' | 'ghost' | 'outline'

const btnClasses: Record<ButtonVariant, string> = {
  primary: 'bg-brand hover:bg-brand-hover text-brand-foreground shadow-2xs',
  danger: 'bg-red-600 hover:bg-red-700 text-white shadow-2xs',
  ghost: 'bg-transparent hover:bg-surface text-body hover:text-heading',
  outline: 'bg-surface-elevated border border-line hover:bg-surface text-heading shadow-2xs',
}

export function Button({
  variant = 'primary',
  disabled,
  loading,
  onClick,
  children,
  type = 'button',
  className = '',
  title,
}: {
  variant?: ButtonVariant
  disabled?: boolean
  loading?: boolean
  onClick?: () => void
  children: ReactNode
  type?: 'button' | 'submit' | 'reset'
  className?: string
  title?: string
}) {
  return (
    <button
      type={type}
      title={title}
      disabled={disabled || loading}
      onClick={onClick}
      className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md text-sm font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer ${btnClasses[variant]} ${className}`}
    >
      {loading && <Loader2 className="w-4 h-4 animate-spin" />}
      {children}
    </button>
  )
}

// ─── Input ────────────────────────────────────────────────────────────────────

export function Input({
  label,
  error,
  ...props
}: React.InputHTMLAttributes<HTMLInputElement> & { label?: string; error?: string }) {
  return (
    <div className="space-y-1">
      {label && <label className="block text-xs font-medium text-muted">{label}</label>}
      <input
        {...props}
        className={`w-full px-3 py-2 rounded-lg bg-surface-elevated border text-sm text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-brand/20 focus:border-brand transition ${
          error ? 'border-red-500' : 'border-line'
        } ${props.className ?? ''}`}
      />
      {error && <p className="text-xs text-red-600">{error}</p>}
    </div>
  )
}

// ─── Select ───────────────────────────────────────────────────────────────────

interface SelectOption {
  value: string
  label: string
  disabled: boolean
}

/** Gom các <option> con thành danh sách (nhận cả mảng lồng nhau) */
function collectOptions(children: ReactNode): SelectOption[] {
  const out: SelectOption[] = []
  Children.forEach(children, (child) => {
    if (!isValidElement<{ value?: string | number; disabled?: boolean; children?: ReactNode }>(child)) return
    if (child.type === 'option') {
      const label = Children.toArray(child.props.children).join('')
      out.push({ value: String(child.props.value ?? label), label, disabled: Boolean(child.props.disabled) })
    } else {
      out.push(...collectOptions(child.props.children))
    }
  })
  return out
}

/**
 * Ô chọn dạng dropdown tự vẽ (thay <select> gốc, vì popup gốc có thể không hiện trong modal có backdrop-blur).
 * Giữ API cũ: truyền các <option> làm children, onChange nhận `e.target.value`.
 */
export function Select({
  label,
  error,
  children,
  value,
  onChange,
  disabled,
  className,
}: React.SelectHTMLAttributes<HTMLSelectElement> & { label?: string; error?: string }) {
  const options = collectOptions(children)
  const current = String(value ?? '')
  const selected = options.find((o) => o.value === current)
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const [rect, setRect] = useState<DOMRect | null>(null)
  const buttonRef = useRef<HTMLButtonElement>(null)
  const listRef = useRef<HTMLDivElement>(null)

  const openList = () => {
    if (disabled || !buttonRef.current) return
    setRect(buttonRef.current.getBoundingClientRect())
    setActive(Math.max(0, options.findIndex((o) => o.value === current)))
    setOpen(true)
  }

  const choose = (opt: SelectOption) => {
    if (opt.disabled) return
    setOpen(false)
    buttonRef.current?.focus()
    if (opt.value !== current) {
      onChange?.({ target: { value: opt.value }, currentTarget: { value: opt.value } } as React.ChangeEvent<HTMLSelectElement>)
    }
  }

  useEffect(() => {
    if (!open) return
    const close = (ev: Event) => {
      if (ev.target instanceof Node && listRef.current?.contains(ev.target)) return
      setOpen(false)
    }
    window.addEventListener('mousedown', close)
    window.addEventListener('resize', close)
    window.addEventListener('scroll', close, true)
    return () => {
      window.removeEventListener('mousedown', close)
      window.removeEventListener('resize', close)
      window.removeEventListener('scroll', close, true)
    }
  }, [open])

  const onKeyDown = (ev: React.KeyboardEvent) => {
    if (!open) {
      if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(ev.key)) {
        ev.preventDefault()
        openList()
      }
      return
    }
    if (ev.key === 'Escape') {
      ev.preventDefault()
      ev.stopPropagation()
      setOpen(false)
    } else if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
      ev.preventDefault()
      const step = ev.key === 'ArrowDown' ? 1 : -1
      setActive((i) => (i + step + options.length) % options.length)
    } else if (ev.key === 'Enter' || ev.key === ' ') {
      ev.preventDefault()
      if (options[active]) choose(options[active])
    } else if (ev.key === 'Tab') {
      setOpen(false)
    }
  }

  const MAX_H = 256
  const spaceBelow = rect ? window.innerHeight - rect.bottom : 0
  const flipUp = rect !== null && spaceBelow < Math.min(MAX_H, options.length * 36 + 8) && rect.top > spaceBelow

  return (
    <div className="space-y-1">
      {label && <label className="block text-xs font-medium text-muted">{label}</label>}
      <button
        ref={buttonRef}
        type="button"
        role="combobox"
        aria-expanded={open}
        aria-haspopup="listbox"
        disabled={disabled}
        onClick={() => (open ? setOpen(false) : openList())}
        onKeyDown={onKeyDown}
        className={`flex w-full items-center justify-between gap-2 px-3 py-2 rounded-lg bg-surface-elevated border text-sm text-heading text-left focus:outline-none focus:ring-2 focus:ring-brand/20 focus:border-brand transition disabled:opacity-60 disabled:cursor-not-allowed cursor-pointer ${
          error ? 'border-red-500' : 'border-line'
        } ${className ?? ''}`}
      >
        <span className="truncate">{selected?.label ?? ''}</span>
        <ChevronDown className="w-4 h-4 shrink-0 text-muted" />
      </button>
      {error && <p className="text-xs text-red-600">{error}</p>}
      {open &&
        rect &&
        createPortal(
          <div
            ref={listRef}
            role="listbox"
            className="fixed z-[100] overflow-y-auto rounded-lg border border-line bg-surface-elevated p-1 shadow-xl"
            style={{
              left: rect.left,
              width: rect.width,
              maxHeight: MAX_H,
              ...(flipUp ? { bottom: window.innerHeight - rect.top + 4 } : { top: rect.bottom + 4 }),
            }}
          >
            {options.map((opt, i) => (
              <div
                key={opt.value}
                role="option"
                aria-selected={opt.value === current}
                aria-disabled={opt.disabled}
                onMouseEnter={() => setActive(i)}
                onMouseDown={(ev) => {
                  ev.preventDefault()
                  choose(opt)
                }}
                className={`flex items-center justify-between gap-2 rounded-md px-2.5 py-1.5 text-sm ${
                  opt.disabled ? 'text-muted/60 cursor-not-allowed' : 'cursor-pointer text-heading'
                } ${i === active ? 'bg-surface' : ''}`}
              >
                <span className="truncate">{opt.label}</span>
                {opt.value === current && <Check className="w-4 h-4 shrink-0 text-brand" />}
              </div>
            ))}
          </div>,
          document.body,
        )}
    </div>
  )
}

// ─── Modal ────────────────────────────────────────────────────────────────────

export function Modal({
  title,
  onClose,
  children,
}: {
  title: string
  onClose: () => void
  children: ReactNode
}) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div className="w-full max-w-md bg-surface-elevated border border-line rounded-xl shadow-2xl">
        <div className="flex items-center justify-between p-5 border-b border-line bg-[#f8fafb] rounded-t-xl">
          <h2 className="text-base font-semibold font-heading text-heading">{title}</h2>
          <button
            onClick={onClose}
            className="text-muted hover:text-heading transition-colors cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  )
}

// ─── Spinner ──────────────────────────────────────────────────────────────────

export function Spinner({ className = 'w-6 h-6' }: { className?: string }) {
  return <Loader2 className={`animate-spin text-brand ${className}`} />
}

// ─── Error alert ─────────────────────────────────────────────────────────────

export function ErrorAlert({ message }: { message: string }) {
  return (
    <div className="rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm px-4 py-3">
      {message}
    </div>
  )
}

// ─── Empty state ─────────────────────────────────────────────────────────────

export function EmptyState({ message }: { message: string }) {
  return (
    <div className="text-center py-12 text-muted text-sm">{message}</div>
  )
}

