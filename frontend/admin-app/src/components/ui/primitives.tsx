/**
 * Reusable UI primitives – không phụ thuộc framework ngoài Tailwind
 */

import type { ReactNode } from 'react'
import { Loader2, X } from 'lucide-react'

// ─── Badge ────────────────────────────────────────────────────────────────────

type BadgeVariant = 'emerald' | 'red' | 'amber' | 'blue' | 'zinc'

const badgeClasses: Record<BadgeVariant, string> = {
  emerald: 'bg-brand/10 text-brand border-brand/30',
  red: 'bg-red-50 text-red-700 border-red-200',
  amber: 'bg-brand/15 text-brand border-brand/30',
  blue: 'bg-surface text-heading border-line',
  zinc: 'bg-surface text-muted border-line',
}

export function Badge({
  variant = 'zinc',
  children,
}: {
  variant?: BadgeVariant
  children: ReactNode
}) {
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold border ${badgeClasses[variant]}`}
    >
      {children}
    </span>
  )
}

// ─── Button ───────────────────────────────────────────────────────────────────

type ButtonVariant = 'primary' | 'danger' | 'ghost' | 'outline'

const btnClasses: Record<ButtonVariant, string> = {
  primary: 'bg-brand hover:bg-brand-hover text-brand-foreground',
  danger: 'bg-red-600 hover:bg-red-700 text-white',
  ghost: 'bg-transparent hover:bg-surface text-body hover:text-heading',
  outline: 'bg-page border border-line hover:bg-surface text-body hover:text-heading',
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
      className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-sm font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer ${btnClasses[variant]} ${className}`}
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
        className={`w-full px-3 py-2 rounded-lg bg-page border text-sm text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-brand/30 focus:border-brand transition ${
          error ? 'border-red-500' : 'border-line'
        } ${props.className ?? ''}`}
      />
      {error && <p className="text-xs text-red-600">{error}</p>}
    </div>
  )
}

// ─── Select ───────────────────────────────────────────────────────────────────

export function Select({
  label,
  error,
  children,
  ...props
}: React.SelectHTMLAttributes<HTMLSelectElement> & { label?: string; error?: string }) {
  return (
    <div className="space-y-1">
      {label && <label className="block text-xs font-medium text-muted">{label}</label>}
      <select
        {...props}
        className={`w-full px-3 py-2 rounded-lg bg-page border text-sm text-heading focus:outline-none focus:ring-2 focus:ring-brand/30 focus:border-brand transition ${
          error ? 'border-red-500' : 'border-line'
        } ${props.className ?? ''}`}
      >
        {children}
      </select>
      {error && <p className="text-xs text-red-600">{error}</p>}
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
      <div className="w-full max-w-md bg-page border border-line rounded-xl shadow-2xl">
        <div className="flex items-center justify-between p-5 border-b border-line bg-surface rounded-t-xl">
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

