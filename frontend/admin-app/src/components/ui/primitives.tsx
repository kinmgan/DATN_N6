/**
 * Reusable UI primitives – không phụ thuộc framework ngoài Tailwind
 */

import type { ReactNode } from 'react'
import { Loader2, X } from 'lucide-react'

// ─── Badge ────────────────────────────────────────────────────────────────────

type BadgeVariant = 'emerald' | 'red' | 'amber' | 'blue' | 'zinc'

const badgeClasses: Record<BadgeVariant, string> = {
  emerald: 'bg-emerald-950 text-emerald-400 border-emerald-800',
  red: 'bg-red-950 text-red-400 border-red-800',
  amber: 'bg-amber-950 text-amber-400 border-amber-800',
  blue: 'bg-blue-950 text-blue-400 border-blue-800',
  zinc: 'bg-zinc-800 text-zinc-400 border-zinc-700',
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
  primary: 'bg-emerald-600 hover:bg-emerald-500 text-white',
  danger: 'bg-red-700 hover:bg-red-600 text-white',
  ghost: 'bg-transparent hover:bg-zinc-800 text-zinc-300',
  outline: 'bg-transparent border border-zinc-700 hover:bg-zinc-800 text-zinc-300',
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
      className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-sm font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed ${btnClasses[variant]} ${className}`}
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
      {label && <label className="block text-xs font-medium text-zinc-400">{label}</label>}
      <input
        {...props}
        className={`w-full px-3 py-2 rounded-lg bg-zinc-800 border text-sm text-zinc-100 placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-emerald-500 transition ${
          error ? 'border-red-600' : 'border-zinc-700'
        } ${props.className ?? ''}`}
      />
      {error && <p className="text-xs text-red-400">{error}</p>}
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
      {label && <label className="block text-xs font-medium text-zinc-400">{label}</label>}
      <select
        {...props}
        className={`w-full px-3 py-2 rounded-lg bg-zinc-800 border text-sm text-zinc-100 focus:outline-none focus:ring-2 focus:ring-emerald-500 transition ${
          error ? 'border-red-600' : 'border-zinc-700'
        } ${props.className ?? ''}`}
      >
        {children}
      </select>
      {error && <p className="text-xs text-red-400">{error}</p>}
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
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div className="w-full max-w-md bg-zinc-900 border border-zinc-800 rounded-xl shadow-2xl">
        <div className="flex items-center justify-between p-5 border-b border-zinc-800">
          <h2 className="text-base font-semibold text-zinc-100">{title}</h2>
          <button
            onClick={onClose}
            className="text-zinc-500 hover:text-zinc-200 transition-colors"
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
  return <Loader2 className={`animate-spin text-emerald-400 ${className}`} />
}

// ─── Error alert ─────────────────────────────────────────────────────────────

export function ErrorAlert({ message }: { message: string }) {
  return (
    <div className="rounded-lg bg-red-950 border border-red-800 text-red-400 text-sm px-4 py-3">
      {message}
    </div>
  )
}

// ─── Empty state ─────────────────────────────────────────────────────────────

export function EmptyState({ message }: { message: string }) {
  return (
    <div className="text-center py-12 text-zinc-500 text-sm">{message}</div>
  )
}

