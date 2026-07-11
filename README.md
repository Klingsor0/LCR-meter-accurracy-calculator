# Agilent 4285A LCR Meter Accuracy Calculator

A desktop application and CLI tool for computing measurement accuracy bounds of
the **Agilent / Keysight 4285A** Precision LCR Meter across its full range of
parameter modes, frequencies, and operating conditions.

Given a measured component value and the instrument settings, the calculator
resolves the accuracy region from the datasheet chart, applies all correction
factors ($K_i$, $K_{osc}$, $N_i$, $A_c$, $K_t$), and returns the uncertainty
bounds $[\,-u,\,+u\,]$ for both displayed quantities (e.g. $C_s$ and $D$,
$L_s$ and $Q$, $Z$ and $\varphi$).

Supported parameter modes: Z–Ph, Cs–D, Cp–D, Cs–Q, Cp–Q, Cs–Rs, Ls–D, Lp–D,
Ls–Q, Lp–Q, Ls–Rs.

---

## System requirements

### Pre-built release (Windows / Linux)

| Platform | Minimum version |
|----------|----------------|
| Windows  | Windows 10 (x86-64) |
| Linux    | glibc ≥ 2.35 — Ubuntu 22.04, Debian 12, Fedora 36, RHEL 9 or later |

No Python installation required. The executable is self-contained.

### Running from source

| Requirement | Version |
|-------------|---------|
| Python | ≥ 3.13 |
| PyQt6  | ≥ 6.11  |
| uv (package manager) | any recent version |

Linux additionally requires the following system libraries for the Qt GUI:

```bash
sudo apt-get install -y \
  libgl1 libglib2.0-0 libegl1 libdbus-1-3 \
  libxcb-cursor0 libxcb-icccm4 libxcb-image0 \
  libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 \
  libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 \
  libxkbcommon-x11-0 libfontconfig1 libfreetype6
```

---

## Installation — pre-built release

1. Go to the [Releases](https://github.com/Klingsor0/LCR-meter-accurracy-calculator/releases) page.
2. Download the binary for your platform:
   - `lcr-meter-accuracy.exe` — Windows
   - `lcr-meter-accuracy` — Linux
3. Run it directly — no installer needed.

On Linux you may need to mark the file as executable first:

```bash
chmod +x lcr-meter-accuracy
./lcr-meter-accuracy
```

---

## Installation — from source

```bash
git clone https://github.com/Klingsor0/LCR-meter-accurracy-calculator.git
cd LCR-meter-accurracy-calculator
uv sync
```

### Launch the GUI

```bash
uv run python main.py
```

### CLI usage

```bash
# Basic calculation
uv run python -m accuracy.calculator \
  --parameter ls_q \
  --frequency 25.2e6 \
  --value_1 220e-9 \
  --value_2 30

# Full options with expression output
uv run python -m accuracy.calculator \
  --parameter cs_d \
  --frequency 1e6 \
  --value_1 100e-12 \
  --value_2 0.001 \
  --integration_time MED \
  --cable_length ZERO \
  --temperature 23.0 \
  --oscillator_level 1.0 \
  --verbose
```

Available `--parameter` values: `z_ph`, `cs_d`, `cp_d`, `cs_q`, `cp_q`,
`cs_rs`, `ls_d`, `lp_d`, `ls_q`, `lp_q`, `ls_rs`.

---

## Documentation

`documentacion/accuracy_calculator_doc.pdf` contains:

- Program architecture and design patterns
- Full impedance formula table with code cross-reference
- Accuracy formulas for all eight regions
- Five worked calculation examples with step-by-step derivations
