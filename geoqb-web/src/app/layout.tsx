import type { Metadata } from 'next'
import { Inter } from 'next/font/google'
import './globals.css'
import { Providers } from './providers'

const inter = Inter({ subsets: ['latin'] })

export const metadata: Metadata = {
  title: 'GeoQB – answers about places from open map data',
  description: 'Stack OpenStreetMap layers on an H3 grid, score places with profiles, and analyze supply, demand and market shares.',
  keywords: 'spatial data, GIS, H3, OpenStreetMap, accessibility, location analysis, site selection, MCP',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en">
      <body className={inter.className}>
        <Providers>{children}</Providers>
      </body>
    </html>
  )
}
