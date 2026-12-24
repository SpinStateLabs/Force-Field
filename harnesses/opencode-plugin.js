// FIELD Enforcement Gate for OpenCode 1 (tool.execute.before) and OpenCode 2 (execute.before).
// harnesses/install.py fills in the two paths and writes this to ~/.config/opencode/plugins/force-field.js.
// Throwing is what stops a call, so anything but a clear allow throws: a deny, no Python, a crash, a hang, bad output.
import { spawn } from "node:child_process"

const PYTHON = "@PYTHON@"
const ADAPTER = "@ADAPTER@"
const TIMEOUT_MS = 25_000 // the adapter answers by itself within 20 s

function verdict(event) {
  return new Promise((resolve) => {
    let out = ""
    const deny = (reason) => resolve({ decision: "deny", reason: `Force-Field [E0]: ${reason}; denied, fail-closed` })
    const child = spawn(PYTHON, [ADAPTER, "opencode"], { stdio: ["pipe", "pipe", "ignore"], windowsHide: true })
    const timer = setTimeout(() => { deny("the gate did not answer in time"); child.kill("SIGKILL") }, TIMEOUT_MS)
    child.on("error", (e) => { clearTimeout(timer); deny(`the gate could not start (${e.code ?? e.message})`) })
    child.stdin.on("error", () => {}) // the exit below reports it
    child.stdout.on("data", (d) => { out += d })
    child.on("close", (code) => {
      clearTimeout(timer)
      try {
        const v = JSON.parse(out)
        if (code === 0 && (v.decision === "allow" || v.decision === "deny")) return resolve(v)
      } catch {}
      deny(`the gate gave no verdict (exit ${code})`)
    })
    child.stdin.end(JSON.stringify(event))
  })
}

async function check(event) {
  const v = await verdict(event)
  if (v.decision !== "allow") throw new Error(v.reason || "Force-Field: denied")
}

// A subagent has a session of its own. The gate counts and remembers per session, so it is told the main one.
async function mainSession(id, get) {
  for (let s = id, up; ; s = up) {
    up = (await get(s))?.parentID
    if (!up) return s
  }
}

export default {
  id: "force-field-gate",
  // OpenCode 1
  server: async ({ directory, client }) => {
    const get = async (id) => (await client.session.get({ path: { id }, throwOnError: true })).data
    return {
      "tool.execute.before": async (input, output) => {
        const sessionID = await mainSession(input.sessionID, get)
        await check({ tool: input.tool, args: output.args, sessionID, callID: input.callID, directory })
      },
    }
  },
  // OpenCode 2
  setup: async (ctx) => {
    const directory = ctx.location.directory
    const get = (sessionID) => ctx.session.get({ sessionID })
    await ctx.tool.hook("execute.before", async (e) => {
      const sessionID = await mainSession(e.sessionID, get)
      await check({ tool: e.tool, args: e.input, sessionID, callID: e.id, directory })
    })
  },
}
