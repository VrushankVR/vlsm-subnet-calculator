# VLSM Subnet Calculator

A **Variable Length Subnet Masking (VLSM)** calculator built with Python + Flask - a portfolio-ready network engineering tool.

![Matrix terminal UI](https://img.shields.io/badge/UI-Matrix%20Terminal-00ff41?style=flat-square&logo=matrix&logoColor=00ff41)
![Python](https://img.shields.io/badge/Python-3.10%2B-00cc33?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-00882b?style=flat-square&logo=flask&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)

---

## What It Does

Given a **base network** (e.g. `192.168.1.0/24`) and a list of subnets with host requirements, this tool automatically allocates non-overlapping IP blocks using VLSM - the same technique used in real enterprise network design.

### Algorithm
1. Sort subnets **largest-first** (greedy - minimises wasted space)
2. Assign each subnet the smallest power-of-2 block that fits the required hosts
3. Align each block to its natural boundary (prevents overlap)
4. Report unallocated remainder blocks

---

## Features

- VLSM allocation with correct subnet boundary alignment
- Handles `/31` point-to-point links and `/32` host routes
- Calculates subnet mask, wildcard mask, first/last host, broadcast
- Space efficiency % per subnet
- Unallocated address space detection
- Export results as CSV or copy as JSON
- 3 built-in quick-fill examples (`/24`, `/16`, `/20`)
- Matrix-terminal UI with live rain animation
- Keyboard shortcut: `Ctrl+Enter` to calculate
- Pure Python standard library core - no external IP dependencies

---

## Project Structure

```
vlsm-subnet-calculator/
├── app.py              # Flask REST API (POST /calculate)
├── vlsm.py             # Core VLSM engine - pure Python, no deps
├── requirements.txt
├── templates/
│   └── index.html      # Single-page UI
└── static/
    ├── styles.css      # Matrix/terminal dark theme
    └── app.js          # Frontend logic, fetch, CSV export
```

---

## Quick Start

```bash
# 1. Clone
git clone https://github.com/VrushankVR/vlsm-subnet-calculator.git
cd vlsm-subnet-calculator

# 2. Install dependency (Flask only)
pip install -r requirements.txt

# 3. Run
python app.py
# Open http://127.0.0.1:5000
```

---

## API Usage

The backend exposes a single REST endpoint - useful for scripting or integration:

```bash
curl -X POST http://127.0.0.1:5000/calculate \
  -H "Content-Type: application/json" \
  -d '{
    "network": "192.168.1.0/24",
    "subnets": [
      {"name": "Engineering",    "hosts": 100},
      {"name": "Management",     "hosts": 50},
      {"name": "Servers",        "hosts": 25},
      {"name": "Point-to-Point", "hosts": 2}
    ]
  }'
```

**Example response:**
```json
{
  "success": true,
  "base_network": "192.168.1.0",
  "prefix_length": 24,
  "total_addresses": 256,
  "addresses_allocated": 226,
  "addresses_remaining": 30,
  "subnets": [
    {
      "name": "Engineering",
      "cidr_notation": "192.168.1.0/25",
      "subnet_mask": "255.255.255.128",
      "wildcard_mask": "0.0.0.127",
      "hosts_required": 100,
      "hosts_usable": 126,
      "first_host": "192.168.1.1",
      "last_host": "192.168.1.126",
      "broadcast_address": "192.168.1.127",
      "block_size": 128
    }
  ],
  "unallocated_blocks": ["192.168.1.226/31", "192.168.1.228/30", "192.168.1.232/29", "192.168.1.240/28"]
}
```

---

## CLI Mode

The core engine also runs standalone via CLI - no Flask needed:

```bash
python vlsm.py
```

---

## Tech Stack

| Layer    | Technology |
|----------|-----------|
| Backend  | Python 3.10+, Flask 3.x |
| Frontend | Vanilla HTML/CSS/JS (no frameworks) |
| Fonts    | Share Tech Mono, VT323 (Google Fonts) |
| Styling  | Custom CSS - Matrix/CRT terminal theme |
| Logic    | Pure Python `ipaddress` stdlib |

---

## Relevance to Network Engineering

VLSM is a core concept tested in:
- Cisco CCNA / CCNP exams
- Network engineering interviews (IP addressing questions)
- Enterprise network design (efficient use of RFC 1918 space)

Built this as a study tool while prepping for networking interviews - figured a working implementation is more useful than flashcards.

---

## License

MIT - free to use, fork, and extend.
