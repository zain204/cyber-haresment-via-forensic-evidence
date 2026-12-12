import * as ToastPrimitive from '@radix-ui/react-toast'
import { X } from 'lucide-react'
import type { ComponentProps, ReactNode } from 'react'
import { Button } from './Button'

export function ToastProvider({ children }: { children: ReactNode }) {
  return (
    <ToastPrimitive.Provider duration={7000} swipeDirection="right">
      {children}
      <ToastPrimitive.Viewport className="ui-toast-viewport" />
    </ToastPrimitive.Provider>
  )
}

interface ToastProps extends Omit<ComponentProps<typeof ToastPrimitive.Root>, 'title'> {
  title: string
  description?: string
}

export function Toast({ title, description, className = '', ...props }: ToastProps) {
  return (
    <ToastPrimitive.Root {...props} className={`ui-toast ${className}`}>
      <div>
        <ToastPrimitive.Title>{title}</ToastPrimitive.Title>
        {description && <ToastPrimitive.Description>{description}</ToastPrimitive.Description>}
      </div>
      <ToastPrimitive.Close asChild>
        <Button size="icon" variant="ghost" aria-label="Dismiss notification">
          <X size={16} aria-hidden="true" />
        </Button>
      </ToastPrimitive.Close>
    </ToastPrimitive.Root>
  )
}
