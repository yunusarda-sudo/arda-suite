# ARDA Suite

[![Full CI](https://github.com/yunusarda-sudo/arda-suite/actions/workflows/full-ci.yml/badge.svg)](https://github.com/yunusarda-sudo/arda-suite/actions/workflows/full-ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)

ARDA Suite is a monorepo with two independent, local-first components:

| Component | Directory | What it is |
| :--- | :--- | :--- |
| **Jarvis + ARDA Core** | [`apps/jarvis/`](apps/jarvis/) | macOS menu bar voice assistant, headless Linux/Raspberry Pi daemon, and a bounded agent execution runtime ([`apps/jarvis/arda/`](apps/jarvis/arda/)) |
| **Shared Memory** | [`services/memory/`](services/memory/) | Standalone vector/graph memory service with MCP (stdio and HTTP) and a local web dashboard |

Each component has its own Python virtual environment, dependencies, installers and test suite. Neither imports the other's source tree; they talk through the memory/configuration boundary. Ollama and Qdrant are external local services and are not vendored. See [Product layout and data policy](docs/PRODUCT_LAYOUT.md).

<p align="center">
  <img src="assets/architecture-flow.svg" alt="Request flow: user input, Jarvis and ARDA Core, permission gate (AUTO / CONFIRM / DENY), execution, Shared Memory service" width="100%" />
</p>

---

## `apps/jarvis/` — assistant and execution runtime

**Desktop assistant (macOS)**
- Menu bar app with push-to-talk (`⌘⇧A`): speak a request, Jarvis interprets and acts on it.
- Dictation emblem (`⌘⇧D`): a small floating emblem that transcribes speech and pastes the text at the active cursor.
- macOS actions (apps, volume, timers, screen lock and similar) and Obsidian note/task sync.
- Local speech-to-text (MLX Whisper / Parakeet) and local LLM via Ollama by default; cloud providers are opt-in.

**Headless daemon (Linux / Raspberry Pi)**
- Runs as a `systemd --user` service with offline Vosk wake-word recognition (`make install-rpi-service`, `make rpi-status`, `make rpi-logs`).

**Bounded execution runtime (`apps/jarvis/arda/`)**
- Tool permission policy: every tool call is classified `AUTO`, `CONFIRM` or `DENY`.
- Lease-fenced acceptance: Core is the only component that advances accepted Git refs, using `git update-ref` compare-and-swap; workers produce candidates only.
- Sandbox executor: workers run in rootless Podman containers.
- Multi-step planner, step verifier and audit trail.
- Model gateway with provider routing, fallback and budget tracking.

Design records for these pieces live in [`apps/jarvis/docs/plans/`](apps/jarvis/docs/plans/) and [`apps/jarvis/docs/specs/`](apps/jarvis/docs/specs/README.md).

## `services/memory/` — Shared Memory service

- Memory store built on [mem0](https://github.com/mem0ai/mem0) + [Qdrant](https://qdrant.tech/), with Ollama for embeddings (`nomic-embed-text`) and fact extraction.
- MCP server over stdio, and over HTTP bound to loopback with bearer-token authentication.
- Reflexion (lesson extraction from failures), rules and compaction pipelines.
- Web dashboard bound to loopback. It has **no authentication**; do not expose it to a network.
- Memory data and credentials live outside the repo (`~/.mem0` and the Qdrant storage directory).

Details: [Shared Memory README](services/memory/README.md), [install guide](services/memory/docs/INSTALL.md), [Raspberry Pi setup](services/memory/docs/RASPBERRY-PI-SETUP.md), [one brain, many workers](services/memory/docs/SINGLE-BRAIN.md).

---

## Status

| Area | Status |
| :--- | :--- |
| P0-A, WP-1 … WP-5, WP-9 (lease fencing, sandbox executor, director, worker fleet, model gateway, control center/CI, external MCP clients) | Merged — see [plans](apps/jarvis/docs/plans/) |
| [WP-6](apps/jarvis/docs/plans/WP6_PI_HARDWARE_AND_RECOVERY_GATE.md) physical Raspberry Pi and recovery gate | **Planned.** The recovery rehearsal script passes in a sandbox; verification on physical Pi hardware has not been done. |
| [WP-7](apps/jarvis/docs/plans/WP7_72H_AUTONOMY_PILOT.md) 72-hour autonomy pilot | **Planned.** Not started; depends on WP-6. |
| [WP-8](apps/jarvis/docs/plans/WP8_MACOS_STANDALONE_RELEASE.md) standalone macOS `.app` / `.dmg` | **Planned.** Today `make app` / `make dmg` produce a local **alias** bundle (`py2app -A`) tied to the developer's repo checkout and `.venv`. It does not run on another Mac. See [release targets](apps/jarvis/docs/release-targets.md). |

**CI** ([`full-ci.yml`](.github/workflows/full-ci.yml)) runs on Ubuntu with Python 3.11. It creates the two isolated venvs and starts a PulseAudio null sink so audio imports work headless. It then runs shell syntax checks, `compileall`, `pip check`, both test suites (about 1,500+ tests in `apps/jarvis`, 870+ in `services/memory`) and the Pi installer safeguard tests. [`installer-safety.yml`](.github/workflows/installer-safety.yml) re-runs the shell and installer checks when installer paths change.

Green CI shows the code works on a Linux VM. It does not cover microphone access, macOS permissions, Raspberry Pi performance or existing memory data. Those need separate checks on the target machine.

---

## Quickstart

### Run the tests (repo root)

On Debian or Ubuntu, install these packages first. The Jarvis tests import `sounddevice`, which needs the system PortAudio library:

```bash
sudo apt-get update
sudo apt-get install make python3-venv libportaudio2
```

```bash
make setup-test-env   # creates apps/jarvis/.venv and services/memory/.venv (uses python3; override with TEST_PYTHON=python3.11)
make test             # runs test-jarvis and test-memory
make test-jarvis      # apps/jarvis suite only
make test-memory      # services/memory suite only
make check-shell      # bash -n / sh -n over the installer and helper scripts
```

To use interpreters from somewhere else:

```bash
make test-jarvis JARVIS_PYTHON=/path/to/python
make test-memory MEMORY_PYTHON=/path/to/python
```

`make setup-test-env` installs `apps/jarvis/requirements-rpi.txt` (the headless dependency set used in CI) and `services/memory/requirements-dev.txt`.

### macOS: Jarvis desktop assistant

```bash
cd apps/jarvis
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp config.local.example.yaml config.local.yaml

make test      # pytest
make doctor    # checks permissions, audio, STT and Ollama
make models    # pre-downloads STT, wake-word and Ollama models
make run       # starts Jarvis (needs microphone, Ollama and an STT model)

make app       # local alias bundle: dist/Jarvis.app (only works on this Mac)
make dmg       # wraps that alias bundle into dist/Jarvis.dmg
```

`./install.sh` in `apps/jarvis/` automates the Homebrew, ffmpeg, audio library and Ollama model setup. `make help` lists all targets. See the [Jarvis README](apps/jarvis/README.md) (Turkish) for usage.

### Linux / Raspberry Pi

```bash
# Shared Memory (Qdrant, Ollama, systemd user services; binds to loopback)
cd services/memory
./scripts/install-pi.sh

# Jarvis headless daemon
cd ../../apps/jarvis
make rpi-check               # read-only preflight
make install-rpi-service     # installs and starts the systemd user service
make rpi-recovery-rehearsal  # arda.recovery backup/restore rehearsal (ARGS=... passes flags)
```

Before upgrading an existing Pi, back up its memory data and check the points listed in [PRODUCT_LAYOUT.md](docs/PRODUCT_LAYOUT.md#data-migration-boundary).

---

## Documentation

- [Docs index](docs/README.md)
- [Jarvis and ARDA Core architecture](apps/jarvis/docs/ARCHITECTURE.md)
- [Engineering notes](docs/ENGINEERING_NOTES.md)
- [Recovery runbook](apps/jarvis/docs/RECOVERY.md)
- [Security policy](SECURITY.md)
- [Contributing](CONTRIBUTING.md)

## License

[Apache License 2.0](LICENSE).
