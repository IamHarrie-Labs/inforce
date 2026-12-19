import type { ReactNode } from 'react'

type Props = { children: ReactNode; href?: string; className?: string; onClick?: () => void }

export default function Button({ children, href, className = '', onClick }: Props) {
  const cls = `inline-block bg-white text-black px-8 py-3.5 rounded-full font-medium text-sm tracking-wide hover:bg-white/90 transition-all duration-300 button-glow ${className}`
  return href ? <a href={href} className={cls} onClick={onClick}>{children}</a> : <button className={cls} onClick={onClick}>{children}</button>
}
