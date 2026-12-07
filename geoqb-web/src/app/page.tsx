'use client'

import { motion } from 'framer-motion'
import {
  Globe,
  Database,
  Zap,
  BarChart3,
  ArrowRight,
  CheckCircle2,
  MapPin,
  Network,
  Sparkles
} from 'lucide-react'
import Link from 'next/link'

export default function HomePage() {
  return (
    <main className="min-h-screen bg-gradient-to-br from-gray-900 via-blue-900 to-gray-900">
      {/* Navigation */}
      <nav className="fixed top-0 w-full bg-gray-900/80 backdrop-blur-lg border-b border-gray-800 z-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center h-16">
            <div className="flex items-center space-x-2">
              <Globe className="w-8 h-8 text-blue-400" />
              <span className="text-2xl font-bold text-white">GeoQB</span>
            </div>
            <div className="flex items-center space-x-6">
              <a href="https://github.com/GeoQB/geoqb" className="text-gray-300 hover:text-white transition">
                GitHub
              </a>
              <Link href="/auth/login" className="text-gray-300 hover:text-white transition">
                Sign In
              </Link>
              <Link
                href="/auth/signup"
                className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg transition font-medium"
              >
                Get Started
              </Link>
            </div>
          </div>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="relative min-h-screen flex items-center justify-center pt-16 px-4">
        {/* Animated background elements */}
        <div className="absolute inset-0 overflow-hidden">
          <motion.div
            className="absolute top-20 left-10 w-72 h-72 bg-blue-500/20 rounded-full blur-3xl"
            animate={{
              scale: [1, 1.2, 1],
              opacity: [0.3, 0.5, 0.3],
            }}
            transition={{
              duration: 8,
              repeat: Infinity,
              ease: "easeInOut",
            }}
          />
          <motion.div
            className="absolute bottom-20 right-10 w-96 h-96 bg-purple-500/20 rounded-full blur-3xl"
            animate={{
              scale: [1.2, 1, 1.2],
              opacity: [0.3, 0.5, 0.3],
            }}
            transition={{
              duration: 10,
              repeat: Infinity,
              ease: "easeInOut",
            }}
          />
        </div>

        <div className="relative z-10 max-w-7xl mx-auto">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8 }}
            className="text-center"
          >
            <motion.div
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.5 }}
              className="inline-block mb-6"
            >
              <span className="inline-flex items-center gap-2 bg-blue-500/10 border border-blue-500/20 rounded-full px-4 py-2 text-blue-300">
                <Sparkles className="w-4 h-4" />
                <span className="text-sm font-medium">Open source · preview</span>
              </span>
            </motion.div>

            <h1 className="text-5xl md:text-7xl font-bold text-white mb-6">
              Answers about places
              <br />
              <span className="text-transparent bg-clip-text bg-gradient-to-r from-blue-400 to-purple-400">
                from open map data
              </span>
            </h1>

            <p className="text-xl md:text-2xl text-gray-300 mb-12 max-w-3xl mx-auto">
              Stack OpenStreetMap layers on one H3 grid, score places for different groups of
              people, find gaps in supply and compare sites through the API or with an AI agent.
              In the browser you build and check the layer stacks.
            </p>

            <div className="flex flex-col sm:flex-row gap-4 justify-center items-center">
              <Link
                href="/auth/signup"
                className="group bg-blue-600 hover:bg-blue-700 text-white px-8 py-4 rounded-lg transition font-semibold text-lg flex items-center gap-2"
              >
                Create account
                <ArrowRight className="w-5 h-5 group-hover:translate-x-1 transition" />
              </Link>
              <Link
                href="/auth/login"
                className="bg-gray-800 hover:bg-gray-700 text-white px-8 py-4 rounded-lg transition font-semibold text-lg border border-gray-700"
              >
                Sign in
              </Link>
            </div>

            <p className="text-gray-400 mt-6">
              Runs locally with one command • Apache License 2.0 • Map data © OpenStreetMap contributors
            </p>
          </motion.div>

          {/* Feature Cards */}
          <motion.div
            initial={{ opacity: 0, y: 40 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.3 }}
            className="grid md:grid-cols-3 gap-6 mt-20"
          >
            <FeatureCard
              icon={<Zap className="w-8 h-8" />}
              title="One grid for all layers"
              description="Every layer is placed on the H3 hexagon grid, so data from different sources lines up cell by cell."
            />
            <FeatureCard
              icon={<Database className="w-8 h-8" />}
              title="OSM Integration"
              description="Layers are built from OpenStreetMap through the Overpass API, or uploaded from your own data."
            />
            <FeatureCard
              icon={<Network className="w-8 h-8" />}
              title="Location models"
              description="Potential scores with profiles, supply and demand (2SFCA) and market shares (Huff model)."
            />
          </motion.div>
        </div>
      </section>

      {/* How It Works Section */}
      <section className="relative py-32 px-4">
        <div className="max-w-7xl mx-auto">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8 }}
            viewport={{ once: true }}
            className="text-center mb-16"
          >
            <h2 className="text-4xl md:text-5xl font-bold text-white mb-6">
              From Data to Insights in 3 Steps
            </h2>
            <p className="text-xl text-gray-300 max-w-2xl mx-auto">
              Building stacks works in the dashboard, through the API and for an AI agent. Scores
              and analyses run through the API or an agent.
            </p>
          </motion.div>

          <div className="grid md:grid-cols-3 gap-8">
            <StepCard
              number="01"
              title="Define Your Layers"
              description="Pick layers from the catalog or define OpenStreetMap tags yourself. The stack sets the area."
              icon={<MapPin className="w-12 h-12 text-blue-400" />}
            />
            <StepCard
              number="02"
              title="Auto-Ingest & Index"
              description="GeoQB fetches the data from OpenStreetMap and places it on the H3 grid in the background."
              icon={<Database className="w-12 h-12 text-purple-400" />}
            />
            <StepCard
              number="03"
              title="Analyze"
              description="Score places for different profiles, find gaps in supply and compare candidate sites, through the API or an AI agent."
              icon={<BarChart3 className="w-12 h-12 text-green-400" />}
            />
          </div>
        </div>
      </section>

      {/* Use Cases Section */}
      <section className="relative py-32 px-4 bg-gray-900/50">
        <div className="max-w-7xl mx-auto">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8 }}
            viewport={{ once: true }}
            className="text-center mb-16"
          >
            <h2 className="text-4xl md:text-5xl font-bold text-white mb-6">
              What you can do with it
            </h2>
            <p className="text-xl text-gray-300">
              Examples from the demos in the repository
            </p>
          </motion.div>

          <div className="grid md:grid-cols-2 gap-8">
            <UseCaseCard
              title="Urban Accessibility Analysis"
              description="Which neighborhoods are well served with schools, doctors or transit, and where are the gaps?"
              metrics={["Potential score per H3 cell", "Supply and demand (2SFCA)", "OpenStreetMap data"]}
            />
            <UseCaseCard
              title="Location profiles"
              description="Describe the surroundings of a location (latitude and longitude) and compare locations for families, students or seniors."
              metrics={["Profiles with signed weights", "Nearby places with OSM links", "Scores between -1 and 1"]}
            />
            <UseCaseCard
              title="ESG & Sustainability"
              description="Green space, transit and everyday services within walking distance."
              metrics={["Attracting and repelling layers", "Distance decay per layer", "Data source in every answer"]}
            />
            <UseCaseCard
              title="Site selection"
              description="Estimate the market share of a new site and which existing sites it draws customers from."
              metrics={["Huff model", "Candidate sites", "Your own demand data"]}
            />
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="relative py-32 px-4">
        <div className="max-w-4xl mx-auto text-center">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8 }}
            viewport={{ once: true }}
          >
            <h2 className="text-4xl md:text-5xl font-bold text-white mb-6">
              Try it on your own questions
            </h2>
            <p className="text-xl text-gray-300 mb-12">
              Start the demo locally, sign in and build your first stack.
            </p>
            <Link
              href="/auth/signup"
              className="inline-flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white px-8 py-4 rounded-lg transition font-semibold text-lg"
            >
              Create account
              <ArrowRight className="w-5 h-5" />
            </Link>
          </motion.div>
        </div>
      </section>

      {/* Footer */}
      <footer className="relative border-t border-gray-800 py-12 px-4">
        <div className="max-w-7xl mx-auto">
          <div className="grid md:grid-cols-4 gap-8">
            <div>
              <div className="flex items-center space-x-2 mb-4">
                <Globe className="w-6 h-6 text-blue-400" />
                <span className="text-xl font-bold text-white">GeoQB</span>
              </div>
              <p className="text-gray-400">
                Answers about places from open map data
              </p>
            </div>
            <div>
              <h3 className="text-white font-semibold mb-4">Product</h3>
              <ul className="space-y-2 text-gray-400">
                <li><Link href="/dashboard">Dashboard</Link></li>
                <li><Link href="/dashboard/layers">Layer library</Link></li>
                <li><Link href="/auth/login">Sign in</Link></li>
              </ul>
            </div>
            <div>
              <h3 className="text-white font-semibold mb-4">Resources</h3>
              <ul className="space-y-2 text-gray-400">
                <li><a href="https://github.com/GeoQB/geoqb">Source code and documentation</a></li>
                <li><a href="https://github.com/GeoQB/geoqb/issues">Issues</a></li>
              </ul>
            </div>
            <div>
              <h3 className="text-white font-semibold mb-4">Legal</h3>
              <ul className="space-y-2 text-gray-400">
                <li><a href="https://github.com/GeoQB/geoqb/blob/main/LICENSE">License (Apache 2.0)</a></li>
                <li><a href="https://www.openstreetmap.org/copyright">OpenStreetMap copyright</a></li>
              </ul>
            </div>
          </div>
          <div className="border-t border-gray-800 mt-12 pt-8 text-center text-gray-400">
            <p>GeoQB is open source under the Apache License 2.0. Map data © OpenStreetMap contributors, ODbL.</p>
          </div>
        </div>
      </footer>
    </main>
  )
}

function FeatureCard({ icon, title, description }: { icon: React.ReactNode; title: string; description: string }) {
  return (
    <motion.div
      whileHover={{ y: -5 }}
      className="bg-gray-800/50 backdrop-blur-sm border border-gray-700 rounded-xl p-6 hover:border-blue-500/50 transition"
    >
      <div className="text-blue-400 mb-4">{icon}</div>
      <h3 className="text-xl font-semibold text-white mb-2">{title}</h3>
      <p className="text-gray-400">{description}</p>
    </motion.div>
  )
}

function StepCard({ number, title, description, icon }: { number: string; title: string; description: string; icon: React.ReactNode }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.8 }}
      viewport={{ once: true }}
      className="relative"
    >
      <div className="bg-gray-800/50 backdrop-blur-sm border border-gray-700 rounded-xl p-8 hover:border-blue-500/50 transition">
        <div className="flex items-center justify-between mb-6">
          <span className="text-6xl font-bold text-gray-700">{number}</span>
          {icon}
        </div>
        <h3 className="text-2xl font-semibold text-white mb-3">{title}</h3>
        <p className="text-gray-400">{description}</p>
      </div>
    </motion.div>
  )
}

function UseCaseCard({ title, description, metrics }: { title: string; description: string; metrics: string[] }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.8 }}
      viewport={{ once: true }}
      className="bg-gray-800/50 backdrop-blur-sm border border-gray-700 rounded-xl p-8 hover:border-blue-500/50 transition"
    >
      <h3 className="text-2xl font-semibold text-white mb-3">{title}</h3>
      <p className="text-gray-400 mb-6">{description}</p>
      <div className="space-y-2">
        {metrics.map((metric, index) => (
          <div key={index} className="flex items-center gap-2 text-sm text-gray-300">
            <CheckCircle2 className="w-4 h-4 text-green-400" />
            <span>{metric}</span>
          </div>
        ))}
      </div>
    </motion.div>
  )
}
