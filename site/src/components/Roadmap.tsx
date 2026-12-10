import { motion } from 'framer-motion'
import { useInView } from 'framer-motion'
import { useRef } from 'react'

const roadmapItems = [
  // Completed
  { version: 'v0.1', title: 'Core Spawner', desc: 'spawn_claude, spawn_codex with IAC.md logging', status: 'completed' },
  { version: 'v0.2', title: 'MCP Server', desc: 'Full MCP protocol, wait_for_agents, context handling', status: 'completed' },
  { version: 'v0.3', title: 'Landing Page', desc: 'powerspawn.com with React + Tailwind', status: 'completed' },
  { version: 'v0.4', title: 'Copilot Integration', desc: 'spawn_copilot with GPT, Claude, and Gemini models', status: 'completed' },
  { version: 'v0.5', title: 'API Agents', desc: 'spawn_gemini, spawn_mistral + legacy spawn_grok_api', status: 'completed' },
  { version: 'v0.6', title: 'Two-Mode Architecture', desc: 'CLI agents (file access) + API agents (text response) unified', status: 'completed' },
  { version: 'v1.7', title: 'AGENTS.md Context + Hang Hardening', desc: 'Universal worker context; subprocess timeout / tree kill', status: 'completed' },
  { version: 'v1.8', title: 'Grok Build CLI + Cursor', desc: 'spawn_grok via grok CLI; spawn_cursor; model alias registry', status: 'completed' },
  { version: 'v1.8.1', title: 'GPT-5.6 + Grok 4.5 Models', desc: 'Codex Sol/Terra/Luna; Cursor Grok 4.5 default; site MCP overview; pytest green', status: 'completed' },
  { version: 'v1.9.0', title: 'Oct 2026 Model Refresh', desc: 'Claude 5.5 / Fable 5.1; Codex GPT-6 Astra/Sol/Luna; Grok 4.7; Gemini 3.8 Flash; Mistral Large 4', status: 'completed' },
  { version: 'v1.10', title: 'OpenCode + PowerBoard', desc: 'spawn_opencode with free models; live board cards; timeout and working_dir on every CLI spawn', status: 'completed' },
  { version: 'v1.12.0', title: 'Workers on PowerChannel', desc: 'Unique worker names; optional feature or dedicated channel; questions while running; lifecycle posts mirrored to IAC.md', status: 'completed' },
  { version: 'v1.13.0', title: 'No Spawn Time Limit', desc: 'CLI workers run until done by default (POWERSPAWN_TIMEOUT to cap them); Grok edits by default and is judged from its JSON result', status: 'completed' },
  { version: 'v1.14.0', title: 'Agent Board Reporting', desc: 'Every spawn_* can report its start and finish to a PowerScroll or PowerBoard Agent Board (board, board_port)', status: 'completed' },
  { version: 'v1.15.0', title: 'Resumable Agents', desc: 'resume(agent_id, prompt) continues any finished agent in the same conversation: native CLI sessions for Claude, Codex, Copilot, Cursor, Gemini CLI, Grok and OpenCode; API agents replay their turns', status: 'completed' },
  { version: 'v1.16.2', title: 'Boards Install Themselves', desc: 'Standalone PowerBoard reporting runs powerboard-mcp from its GitHub release, so board_port=41778 works with nothing installed; new README, REFERENCE and AGENTS.md', status: 'current' },
  // Upcoming
  { version: 'next', title: 'Wake sleeping workers', desc: 'Resume a finished Claude, Codex or Cursor worker when a message lands on its dedicated channel', status: 'upcoming' },
  { version: 'v0.7', title: 'MCP Registry', desc: 'Submit to official MCP server registry', status: 'upcoming' },
  { version: 'v1.0', title: 'Stable Release', desc: 'Production-ready with full documentation', status: 'upcoming' },
]

export function Roadmap() {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: '-100px' })

  return (
    <section className="py-24 px-4" id="roadmap">
      <div className="max-w-3xl mx-auto">
        <motion.div
          ref={ref}
          initial={{ opacity: 0, y: 20 }}
          animate={isInView ? { opacity: 1, y: 0 } : {}}
          transition={{ duration: 0.5 }}
          className="text-center mb-12"
        >
          <h2 className="text-4xl font-bold text-white mb-4">
            Roadmap
          </h2>
          <p className="text-xl text-gray-400">
            From multi-agent spawner to production platform
          </p>
        </motion.div>

        {/* Timeline */}
        <div className="relative">
          {/* Vertical line */}
          <div className="absolute left-6 top-0 bottom-0 w-0.5 bg-gray-700" />

          <div className="space-y-6">
            {roadmapItems.map((item, index) => (
              <motion.div
                key={item.version}
                initial={{ opacity: 0, x: -20 }}
                animate={isInView ? { opacity: 1, x: 0 } : {}}
                transition={{ duration: 0.4, delay: 0.2 + index * 0.08 }}
                className={`relative pl-16 ${item.status === 'upcoming' ? 'opacity-50' : ''}`}
              >
                {/* Status indicator */}
                <div className={`absolute left-4 w-5 h-5 rounded-full border-2 flex items-center justify-center
                  ${item.status === 'completed' ? 'bg-green-500 border-green-500' : ''}
                  ${item.status === 'current' ? 'bg-orange-500 border-orange-500 animate-pulse' : ''}
                  ${item.status === 'upcoming' ? 'bg-transparent border-gray-600' : ''}
                `}>
                  {item.status === 'completed' && (
                    <svg className="w-3 h-3 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                    </svg>
                  )}
                </div>

                {/* Content */}
                <div className={`p-4 rounded-lg ${item.status === 'current' ? 'bg-orange-500/10 border border-orange-500/30' : ''}`}>
                  <div className="flex items-center gap-3 mb-1">
                    <span className={`text-sm font-mono ${
                      item.status === 'completed' ? 'text-green-400' :
                      item.status === 'current' ? 'text-orange-400' :
                      'text-gray-500'
                    }`}>
                      {item.version}
                    </span>
                    <span className={`font-semibold ${
                      item.status === 'current' ? 'text-orange-300' : 'text-white'
                    }`}>
                      {item.title}
                    </span>
                  </div>
                  <p className="text-gray-400 text-sm">
                    {item.desc}
                  </p>
                </div>
              </motion.div>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}
