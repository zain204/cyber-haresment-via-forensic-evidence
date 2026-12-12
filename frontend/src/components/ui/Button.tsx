import type { ComponentPropsWithRef } from 'react'

interface ButtonStyle {
  variant?: 'primary' | 'secondary' | 'ghost'
  size?: 'default' | 'small' | 'icon'
}

export function Button({
  className = '',
  variant = 'primary',
  size = 'default',
  type = 'button',
  ...props
}: ComponentPropsWithRef<'button'> & ButtonStyle) {
  return (
    <button
      {...props}
      type={type}
      className={`ui-button ${className}`}
      data-variant={variant}
      data-size={size}
    />
  )
}

export function ButtonLink({
  className = '',
  variant = 'primary',
  size = 'default',
  ...props
}: ComponentPropsWithRef<'a'> & ButtonStyle & { href: string }) {
  return (
    <a
      {...props}
      className={`ui-button ${className}`}
      data-variant={variant}
      data-size={size}
    />
  )
}
