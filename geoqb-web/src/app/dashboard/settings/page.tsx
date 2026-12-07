'use client'

import { useState } from 'react'
import Link from 'next/link'
import { useAuthStore } from '@/lib/store'
import { User, Mail, Lock, Save } from 'lucide-react'

// Neither the dashboard nor the API can change the profile, the password, 2FA or
// notifications yet, so this page shows the account and keeps those forms disabled.
const disabledButton =
  'inline-flex items-center gap-2 bg-blue-600 text-white px-6 py-3 rounded-lg transition font-medium disabled:bg-gray-700 disabled:text-gray-400 disabled:cursor-not-allowed'

const toggle =
  "w-11 h-6 bg-gray-700 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600 peer-disabled:opacity-60"

export default function SettingsPage() {
  const { user } = useAuthStore()
  const [activeTab, setActiveTab] = useState('profile')

  const tabs = [
    { id: 'profile', name: 'Profile', icon: User },
    { id: 'security', name: 'Security', icon: Lock },
    { id: 'notifications', name: 'Notifications', icon: Mail },
  ]

  return (
    <div className="max-w-4xl mx-auto">
      <div className="mb-8 rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-amber-200">
        <p className="font-semibold">This page is a design preview.</p>
        <p className="text-sm">
          It shows your account. Profile and password changes, two-factor authentication and
          notifications are not implemented, neither here nor in the API, so these forms are
          disabled. There is no supported way yet to change a password or e-mail address or to
          delete an account.
        </p>
      </div>

      <div className="mb-8">
        <h1 className="text-3xl font-bold text-white mb-2">Settings</h1>
        <p className="text-gray-400">Your account on this GeoQB server</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Sidebar */}
        <div className="lg:col-span-1">
          <nav className="space-y-1">
            {tabs.map((tab) => {
              const Icon = tab.icon
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`w-full flex items-center gap-3 px-4 py-3 rounded-lg transition ${
                    activeTab === tab.id
                      ? 'bg-blue-600 text-white'
                      : 'text-gray-400 hover:bg-gray-800 hover:text-white'
                  }`}
                >
                  <Icon className="w-5 h-5" />
                  <span className="font-medium">{tab.name}</span>
                </button>
              )
            })}
          </nav>
        </div>

        {/* Content */}
        <div className="lg:col-span-3">
          <div className="bg-gray-800/50 backdrop-blur-sm border border-gray-700 rounded-xl p-8">
            {activeTab === 'profile' && (
              <div>
                <h2 className="text-xl font-bold text-white mb-6">Profile Information</h2>

                <div className="space-y-6">
                  <div>
                    <label htmlFor="full_name" className="block text-sm font-medium text-gray-300 mb-2">
                      Full Name
                    </label>
                    <input
                      id="full_name"
                      type="text"
                      readOnly
                      value={user?.full_name ?? ''}
                      className="w-full px-4 py-3 bg-gray-900/50 border border-gray-600 rounded-lg text-white cursor-default focus:outline-none"
                    />
                  </div>

                  <div>
                    <label htmlFor="email" className="block text-sm font-medium text-gray-300 mb-2">
                      Email Address
                    </label>
                    <input
                      id="email"
                      type="email"
                      readOnly
                      value={user?.email ?? ''}
                      className="w-full px-4 py-3 bg-gray-900/50 border border-gray-600 rounded-lg text-white cursor-default focus:outline-none"
                    />
                  </div>

                  <div>
                    <p className="block text-sm font-medium text-gray-300 mb-2">Current Plan</p>
                    <div className="flex items-center justify-between p-4 bg-gray-900/50 border border-gray-600 rounded-lg">
                      <div>
                        <p className="text-white font-semibold capitalize">{user?.plan} Plan</p>
                        <p className="text-sm text-gray-400">
                          Layer and query limits are set per plan in the API configuration.
                        </p>
                      </div>
                      <Link
                        href="/dashboard/billing"
                        className="text-blue-400 hover:text-blue-300 text-sm font-medium whitespace-nowrap"
                      >
                        View plans →
                      </Link>
                    </div>
                  </div>

                  <button
                    type="button"
                    disabled
                    title="Not implemented: name and e-mail cannot be changed yet."
                    className={disabledButton}
                  >
                    <Save className="w-4 h-4" />
                    Save Changes
                  </button>
                </div>
              </div>
            )}

            {activeTab === 'security' && (
              <div>
                <h2 className="text-xl font-bold text-white mb-2">Security Settings</h2>
                <p className="text-sm text-gray-400 mb-6">
                  The password cannot be changed yet, neither here nor in the API.
                </p>

                <fieldset disabled className="space-y-6">
                  <div>
                    <label htmlFor="current_password" className="block text-sm font-medium text-gray-300 mb-2">
                      Current Password
                    </label>
                    <input
                      id="current_password"
                      type="password"
                      className="w-full px-4 py-3 bg-gray-900/50 border border-gray-600 rounded-lg text-white placeholder-gray-400 disabled:cursor-not-allowed disabled:opacity-60"
                    />
                  </div>

                  <div>
                    <label htmlFor="new_password" className="block text-sm font-medium text-gray-300 mb-2">
                      New Password
                    </label>
                    <input
                      id="new_password"
                      type="password"
                      className="w-full px-4 py-3 bg-gray-900/50 border border-gray-600 rounded-lg text-white placeholder-gray-400 disabled:cursor-not-allowed disabled:opacity-60"
                    />
                  </div>

                  <div>
                    <label htmlFor="confirm_password" className="block text-sm font-medium text-gray-300 mb-2">
                      Confirm New Password
                    </label>
                    <input
                      id="confirm_password"
                      type="password"
                      className="w-full px-4 py-3 bg-gray-900/50 border border-gray-600 rounded-lg text-white placeholder-gray-400 disabled:cursor-not-allowed disabled:opacity-60"
                    />
                  </div>

                  <button type="button" className={disabledButton}>
                    <Lock className="w-4 h-4" />
                    Change Password
                  </button>
                </fieldset>

                <div className="mt-8 pt-8 border-t border-gray-700">
                  <h3 className="text-lg font-semibold text-white mb-4">Two-Factor Authentication</h3>
                  <p className="text-gray-400 mb-4">
                    Not available: GeoQB has no two-factor authentication.
                  </p>
                  <button
                    type="button"
                    disabled
                    className="text-blue-400 text-sm font-medium disabled:text-gray-500 disabled:cursor-not-allowed"
                  >
                    Enable 2FA →
                  </button>
                </div>
              </div>
            )}

            {activeTab === 'notifications' && (
              <div>
                <h2 className="text-xl font-bold text-white mb-2">Notification Preferences</h2>
                <p className="text-sm text-gray-400 mb-6">
                  GeoQB sends no notifications. These switches only show the design.
                </p>

                <fieldset disabled>
                  <div className="space-y-6">
                    {[
                      ['Email Notifications', 'Receive updates about your layers and workspace', true],
                      ['Layer Processing Complete', 'Get notified when layer ingestion completes', true],
                      ['Usage Alerts', 'Alerts when approaching plan limits', true],
                      ['Product Updates', 'New features and product announcements', false],
                    ].map(([title, text, on]) => (
                      <div key={String(title)} className="flex items-center justify-between">
                        <div>
                          <p className="text-white font-medium">{title}</p>
                          <p className="text-sm text-gray-400">{text}</p>
                        </div>
                        <label className="relative inline-flex items-center cursor-not-allowed">
                          <input
                            type="checkbox"
                            className="sr-only peer"
                            defaultChecked={Boolean(on)}
                            aria-label={String(title)}
                          />
                          <div className={toggle}></div>
                        </label>
                      </div>
                    ))}
                  </div>

                  <button type="button" className={`mt-6 ${disabledButton}`}>
                    <Save className="w-4 h-4" />
                    Save Preferences
                  </button>
                </fieldset>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
