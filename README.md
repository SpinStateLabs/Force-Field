# Force-Field

Force-Field is the agentic harness for safer AI from Spin State Labs, and this repository is its Claude Code plugin marketplace. **FORCE** governs what the model says: no flattery, premises challenged, sources cited, reasoning shown, confidence tagged. **FIELD** governs what an agent may do: a per-agent manifest plus a local Enforcement Gate with a kill switch, protected paths, tool-call budgets and a hash-chained ledger. In Claude Code, one install brings in both.

Other tools watch what your agent does. Force-Field also governs what it says.

Built for developers and small teams. It works alongside Claude Code managed settings and enterprise security suites; it does not replace them.

## What runs where

- **Default (local) mode:** the Enforcement Gate and its ledger run on your machine, and the plugin makes no network calls of its own.
- **Estate mode (opt-in):** setting `estate_mode=estate` connects the plugin to a FIELD estate you point it at. Conformance Sentinel, the control-plane service that checks agent actions against the manifest, runs in the estate, not in the default local install. In estate mode the MCP traffic of the `field-estate` server goes to your estate URL.

Details: [plugins/force-field/README.md](plugins/force-field/README.md#what-it-runs-sends-or-fetches).

## Limits

- The gate's command parser is an accident guard, not a security boundary. See [FIELD.md](plugins/force-field/FIELD.md).
- Claude Code settings such as `disableAllHooks` (and `--bare`) turn the gate off, and managed settings can disable plugin hooks, which leaves governed projects unprotected until re-enabled.
- Federated, Identity and Delegation remain declared in the manifest, not enforced. FIELD.md's "Runtime enforcement" section and the ledger-index subsection ("what remains Declared") say which controls the gate enforces. There is no separate Enforced-vs-Declared table in this repository yet.

## What's in the marketplace?

Two layers, three plugins, one marketplace:

| Layer | What it does | Plugin | Status |
|---|---|---|---|
| **FORCE** | Runtime prompt protocol. Constrains what an AI *says*. | `force` | ✅ v1.0 shipped |
| **FIELD** | Design-time governance for agentic AI. Constrains how an agent is *deployed and accountable*. | `field` | ✅ v1.0 shipped |
| **Force-Field** | Umbrella: installs both, plus a skill on how they compose. | `force-field` | ✅ v1.0 shipped |

FORCE neutralizes sycophancy and hallucination on individual responses. FIELD governs how an autonomous agent is harnessed, who owns it, and how it federates — captured in a per-agent governance manifest (Federated / Identity / Enforcement / Ledger / Delegation). They compose: every FIELD-governed agent runs FORCE at runtime.

See [ROADMAP.md](ROADMAP.md) for the full picture.

## Install the marketplace

In any Claude Code session:

```
/plugin marketplace add SpinStateLabs/Force-Field
```

Then install plugins:

```
/plugin install force@force-field
/plugin install field@force-field
/plugin install force-field@force-field   # or this one alone: installs force + field as dependencies
/reload-plugins
```

Verify with `/force` (current FORCE state) and `/field` (current FIELD state).

## What is FORCE?

A five-letter prompt protocol designed at Spin State Labs to neutralize the two failure modes of every modern LLM: **sycophancy** (blind agreement) and **hallucination** (confident fabrication).

- **F** — Forbid Flattery & Force Corrections
- **O** — Oppose the Premise
- **R** — Reference Verified Sources
- **C** — Chain-of-Thought
- **E** — Express Uncertainty

The full kit (one-pager PDF, Claude.ai system prompt, n8n workflow, this plugin) lives at [spinstatelabs.ca/force](https://spinstatelabs.ca/force).

## Repo structure

```
Force-Field/
├── .claude-plugin/
│   └── marketplace.json              # Marketplace catalog
├── plugins/
│   ├── force/                        # FORCE plugin (v1.0 shipped)
│   │   ├── .claude-plugin/
│   │   │   └── plugin.json
│   │   ├── skills/
│   │   │   └── force/
│   │   │       ├── SKILL.md
│   │   │       ├── protocol.md
│   │   │       └── protocol-defaults.json
│   │   ├── commands/
│   │   │   └── force.md
│   │   └── README.md
│   └── field/                        # FIELD plugin (v1.0 shipped)
│       ├── .claude-plugin/
│       │   └── plugin.json
│       ├── skills/
│       │   └── field/
│       │       ├── SKILL.md
│       │       ├── framework.md
│       │       ├── manifest-schema.json
│       │       ├── field-defaults.json
│       │       └── templates/        # 4 per-agent manifest templates
│       ├── commands/
│       │   └── field.md
│       ├── install.ps1 / install.sh
│       ├── INSTALL.md
│       └── README.md
├── .github/
│   └── workflows/
│       └── validate.yml              # JSON schema validation on push
├── LICENSE                           # MIT
├── CHANGELOG.md
├── CONTRIBUTING.md
├── ROADMAP.md                        # FORCE + FIELD shipped
└── README.md
```

## Development

To test changes locally before pushing:

```
/plugin marketplace add ./path/to/Force-Field
/plugin install force@force-field
```

The local path version lets you iterate without pushing every change.

## Versioning

Plugin versions follow [SemVer](https://semver.org/). To release a new version:

1. Update `version` in `plugins/<name>/.claude-plugin/plugin.json`
2. Update the matching plugin entry in `.claude-plugin/marketplace.json`
3. Add a section to `CHANGELOG.md`
4. Tag the commit: `git tag v1.x.x && git push --tags`

Users get the new version when they run `/plugin marketplace update force-field`.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). The marketplace is curated, not community-open — pull requests welcome for bug fixes and protocol refinements; new plugins by discussion only.

## License

MIT — see [LICENSE](LICENSE).

## About Spin State Labs

[Spin State Labs](https://spinstatelabs.ca) — a Waterloo-based AI and quantum company. The Force Field Protocol is the internal standard we apply to every client deliverable. We share it because the finance industry needs higher AI hygiene, and frameworks travel faster than they spread by accident.

## The prompt, directly

No install needed — the canonical FORCE system prompt (plus inline variant) is a text file:
**[docs/FORCE_PROMPT.txt](docs/FORCE_PROMPT.txt)** — paste into custom instructions on Claude, GPT, Gemini, or any capable model.

## Assets

One-pagers (also served from the landing pages):

- FORCE one-pager: [dark](docs/assets/SpinStateLabs_FORCE_OnePager.pdf) · [light](docs/assets/SpinStateLabs_FORCE_OnePager_Light.pdf)
- FIELD one-pager: [dark](docs/assets/SpinStateLabs_FIELD_OnePager.pdf) · [light](docs/assets/SpinStateLabs_FIELD_OnePager_Light.pdf)

Landing pages: [spinstatelabs.ca/force](https://spinstatelabs.ca/force) · [spinstatelabs.ca/field](https://spinstatelabs.ca/field)
