<div align="center">

# 🎮 ClaudePlayer

### 🤖 An AI-powered Game Boy agent that plays games autonomously using Claude's vision

[![Python 3.10+](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Anthropic Claude](https://img.shields.io/badge/Claude-Anthropic-CC785C?style=for-the-badge&logo=anthropic&logoColor=white)](https://anthropic.com)
[![Game Boy](https://img.shields.io/badge/Game%20Boy-Emulator-6DB33F?style=for-the-badge&logo=nintendo&logoColor=white)](#)
[![License](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)](#)
[![CI](https://img.shields.io/github/actions/workflow/status/your-username/ClaudePlayer/ci.yml?style=for-the-badge&logo=githubactions&logoColor=white&label=CI)](https://github.com/your-username/ClaudePlayer/actions)

<br/>

<img src="https://img.shields.io/badge/STATUS-EXPERIMENTAL-red?style=flat-square" alt="status"/>

*Claude sees the screen. Claude thinks. Claude plays.*

</div>

---

## 🧠 What is this?

ClaudePlayer connects a **Game Boy emulator** ([PyBoy](https://github.com/Baekalfen/PyBoy)) to **Claude's vision API**, creating an autonomous agent that can analyze game screenshots, reason about game state, and send controller inputs — all in real time.

It was built to play **Pokémon Red/Blue**, but the architecture is game-agnostic.

### ✨ Key Features

| | Feature | Description |
|---|---------|-------------|
| 👁️ | **Vision-driven gameplay** | Claude sees actual game screenshots and decides what to do |
| 🧠 | **Extended thinking** | Uses Claude's chain-of-thought reasoning for complex decisions |
| 💾 | **Structured memory** | Tracks items, NPCs, locations, quests, and game mechanics |
| ⏯️ | **Two play modes** | Turn-based (methodical) or continuous (real-time) |
| 📊 | **Rate limiting** | Built-in sliding window rate limiter for API calls |
| 📝 | **Auto-summarization** | Periodically compresses game history to maintain context |
| 🔧 | **Tool system** | Extensible decorator-based tool registry |

---

## 🚀 Getting Started

### Prerequisites

- Python 3.10+
- An [Anthropic API key](https://console.anthropic.com/)
- A Game Boy ROM file (`.gb`)
- [Pipenv](https://pipenv.pypa.io/)

### ⚡ Installation

```bash
# Clone the repo
git clone https://github.com/your-username/ClaudePlayer.git
cd ClaudePlayer

# Install dependencies
pipenv install

# Set up your API key
echo "ANTHROPIC_API_KEY=your-key-here" > .env
```

### 🕹️ Usage

```bash
# Place your ROM in the project directory, then:
pipenv run python play.py

# Or with a custom config:
pipenv run python play.py --config my_config.json
```

---

## ⚙️ Configuration

All settings live in `config.json`:

```jsonc
{
  "ROM_PATH": "pokemon.gb",         // 📁 Path to your ROM
  "EMULATION_MODE": "turn_based",   // ⏯️ "turn_based" or "continuous"
  "EMULATION_SPEED": 1,             // ⚡ Speed multiplier
  "ENABLE_SOUND": false,            // 🔊 Audio (continuous mode only)

  "MODEL_DEFAULTS": {
    "MODEL": "claude-sonnet-4-5-20250929",
    "THINKING": true,               // 🧠 Extended thinking
    "MAX_TOKENS": 4096,
    "THINKING_BUDGET": 1600
  },

  "RATE_LIMITS": {
    "RPM": 50,                      // 🔄 Requests per minute
    "INPUT_TPM": 50000,             // 📥 Input tokens per minute
    "OUTPUT_TPM": 10000             // 📤 Output tokens per minute
  }
}
```

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────┐
│                  GameAgent                   │
│          (Main Orchestrator Loop)            │
├──────────┬──────────┬───────────┬───────────┤
│ 🖥️       │ 🤖       │ 🧰        │ 💾        │
│ PyBoy    │ Claude   │ Tool      │ Game      │
│ Emulator │ Interface│ Registry  │ State     │
│          │          │           │ & Memory  │
└──────────┴──────────┴───────────┴───────────┘
```

### 📂 Project Structure

```
ClaudePlayer/
├── 🎮 play.py                    # Entry point
├── ⚙️ config.json                 # Runtime configuration
├── 📦 Pipfile                     # Dependencies
├── 🛠️ emu_setup.py                # Save state utility
└── 🧩 claude_player/
    ├── main.py                   # CLI entry point
    ├── agent/
    │   ├── game_agent.py         # 🎯 Core game loop
    │   └── summary_generator.py  # 📝 Context summarization
    ├── config/
    │   ├── config_loader.py      # JSON config loading
    │   └── config_class.py       # Config type definitions
    ├── state/
    │   └── game_state.py         # 💾 Memory & state tracking
    ├── interface/
    │   └── claude_interface.py   # 🤖 Claude API + rate limiting
    ├── tools/
    │   ├── tool_registry.py      # 🧰 Tool decorator system
    │   └── tool_setup.py         # Tool definitions
    └── utils/
        ├── game_utils.py         # 🎮 Input parsing & screenshots
        ├── memory_reader.py      # 🔍 ROM memory access
        ├── stats_sender.py       # 📊 Redis logging
        ├── message_utils.py      # API response processing
        └── console_printer.py    # 🖨️ Rich terminal output
```

---

## 🎯 How It Works

1. **📸 Capture** — PyBoy renders a frame and a screenshot is taken
2. **📡 Send** — The screenshot + game state is sent to Claude
3. **🧠 Think** — Claude analyzes the screen with extended thinking
4. **🛠️ Act** — Claude calls tools: `send_inputs`, memory operations, etc.
5. **🔁 Repeat** — Results feed back into the next turn

### 🎮 Input Notation

The agent uses a compact notation for button presses:

| Code | Button | Example |
|------|--------|---------|
| `U` | Up | `U5` = Up for 5 frames |
| `D` | Down | `D3` = Down for 3 frames |
| `L` | Left | `L2` = Left for 2 frames |
| `R` | Right | `R10` = Right for 10 frames |
| `A` | A Button | `A2` = A for 2 frames |
| `B` | B Button | `B1` = B for 1 frame |
| `S` | Start | `S2` = Start for 2 frames |
| `E` | Select | `E1` = Select for 1 frame |

**Example:** `R5 U2 A2` = Move right 5 frames, up 2 frames, press A for 2 frames

---

## 🧰 Available Agent Tools

| Tool | Description |
|------|-------------|
| `send_inputs` | 🎮 Send button sequences to the emulator |
| `set_game` | 🏷️ Identify the current game |
| `set_current_goal` | 🎯 Update the current gameplay objective |
| `add_to_memory` | 💾 Store info (items, NPCs, locations, quests) |
| `remove_from_memory` | 🗑️ Remove a memory entry |
| `update_memory_item` | ✏️ Update an existing memory entry |
| `toggle_thinking` | 🧠 Toggle extended thinking on/off |

---

## 📊 Optional: Redis Logging

Enable real-time stats streaming to Redis for monitoring:

```json
{
  "REDIS_LOGS": {
    "ENABLED": true,
    "HOST": "localhost",
    "PORT": 6379
  }
}
```

---

## 📄 License

MIT

---

<div align="center">

*Built with* 🤖 *Claude and* ❤️

**[⬆ Back to top](#-claudeplayer)**

</div>
