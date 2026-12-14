import * as DialogPrimitive from '@radix-ui/react-dialog'
import * as MenuPrimitive from '@radix-ui/react-dropdown-menu'
import * as TooltipPrimitive from '@radix-ui/react-tooltip'
import { X } from 'lucide-react'
import type { ComponentProps, ReactElement, ReactNode } from 'react'
import { Button } from './Button'

interface DialogProps extends ComponentProps<typeof DialogPrimitive.Root> {
  trigger: ReactElement
  title: string
  description?: string
}

export function Dialog({ trigger, title, description, children, ...props }: DialogProps) {
  return (
    <DialogPrimitive.Root {...props}>
      <DialogPrimitive.Trigger asChild>{trigger}</DialogPrimitive.Trigger>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay className="ui-overlay" />
        <DialogPrimitive.Content
          className="ui-dialog"
          {...(!description && { 'aria-describedby': undefined })}
        >
          <header className="ui-dialog__header">
            <DialogPrimitive.Title>{title}</DialogPrimitive.Title>
            <DialogPrimitive.Close asChild>
              <Button size="icon" variant="ghost" aria-label="Close dialog">
                <X size={18} aria-hidden="true" />
              </Button>
            </DialogPrimitive.Close>
          </header>
          {description && <DialogPrimitive.Description>{description}</DialogPrimitive.Description>}
          <div className="ui-dialog__body">{children}</div>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  )
}

interface DropdownMenuProps extends ComponentProps<typeof MenuPrimitive.Root> {
  trigger: ReactElement
  align?: ComponentProps<typeof MenuPrimitive.Content>['align']
}

export function DropdownMenu({ trigger, align = 'end', children, ...props }: DropdownMenuProps) {
  return (
    <MenuPrimitive.Root {...props}>
      <MenuPrimitive.Trigger asChild>{trigger}</MenuPrimitive.Trigger>
      <MenuPrimitive.Portal>
        <MenuPrimitive.Content className="ui-menu" align={align} sideOffset={8}>
          {children}
        </MenuPrimitive.Content>
      </MenuPrimitive.Portal>
    </MenuPrimitive.Root>
  )
}

export function DropdownItem(props: ComponentProps<typeof MenuPrimitive.Item>) {
  return <MenuPrimitive.Item {...props} className={`ui-menu__item ${props.className ?? ''}`} />
}

export function TooltipProvider({ children }: { children: ReactNode }) {
  return <TooltipPrimitive.Provider delayDuration={400}>{children}</TooltipPrimitive.Provider>
}

export function Tooltip({ content, children, side }: {
  content: string
  children: ReactElement
  side?: ComponentProps<typeof TooltipPrimitive.Content>['side']
}) {
  return (
    <TooltipPrimitive.Root>
      <TooltipPrimitive.Trigger asChild>{children}</TooltipPrimitive.Trigger>
      <TooltipPrimitive.Portal>
        <TooltipPrimitive.Content className="ui-tooltip" side={side} sideOffset={8}>
          {content}
          <TooltipPrimitive.Arrow className="ui-tooltip__arrow" />
        </TooltipPrimitive.Content>
      </TooltipPrimitive.Portal>
    </TooltipPrimitive.Root>
  )
}
