import * as TabsPrimitive from '@radix-ui/react-tabs'
import type { ComponentProps } from 'react'

export function Tabs(props: ComponentProps<typeof TabsPrimitive.Root>) {
  return <TabsPrimitive.Root {...props} />
}

export function TabList(props: ComponentProps<typeof TabsPrimitive.List>) {
  return <TabsPrimitive.List {...props} className={`ui-tabs__list ${props.className ?? ''}`} />
}

export function Tab(props: ComponentProps<typeof TabsPrimitive.Trigger>) {
  return <TabsPrimitive.Trigger {...props} className={`ui-tabs__tab ${props.className ?? ''}`} />
}

export function TabPanel(props: ComponentProps<typeof TabsPrimitive.Content>) {
  return <TabsPrimitive.Content {...props} className={`ui-tabs__panel ${props.className ?? ''}`} />
}
