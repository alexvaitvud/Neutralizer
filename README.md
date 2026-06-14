# Neutralizer

A reversible shot-neutralization gizmo for ACEScg pipelines, built to live on the
Hiero / Nuke Studio timeline and travel with the shot into Nuke.

Its defining feature is portability across Hiero and Nuke. Set the neutral balance
per shot directly on the timeline as a soft effect, then carry that exact correction
into Nuke with the clip: copy/paste (Ctrl+C / Ctrl+V) a shot into a Nuke script, or
export the timeline from Hiero, and the effect travels with it. One gizmo file backs
both the timeline soft effect and the Nuke node.

Under the hood it pairs a white-balance model in Bradford LMS space with an OCIO CDL
grading block (exposure, contrast, offset, power, saturation) and runs in both
forward and exact-inverse directions, bringing heterogeneous plates to a common
neutral baseline before set extension, plate integration and creative compositing.

It is a **manual, technical baseline tool** — not a creative grader and not a
Kelvin/Duv white-balance system.

![Neutralizer as a Hiero timeline soft effect](screenshot_hiero.png)

![Neutralizer in Nuke: Direct and Reversed instances with a round-trip difference check](screenshot_nuke.png)


---

## When to use it / when not to

Use it for:

- per-shot plate neutralization and shot matching;
- establishing a single baseline correction before compositing;
- neutral viewing of mixed material on a timeline;
- reversible technical plate grades.

Do **not** use it for:

- creative look design;
- a replacement for Grade / ColorCorrect / Curves / channel-specific work;
- RAW decoding or physically accurate Kelvin/Duv white balance.

---

## Requirements

- **Nuke / Nuke Studio / Hiero 15.1** (developed and tested on 15.1v10).
- An **OCIO / ACES** config exposing the `scene_linear` role.
- **Input must be ACEScg scene-linear** (AP1, ACES white ≈ D60). This is a hard
  precondition — see [Reversibility and limitations](#reversibility-and-limitations).

---

## Installation

The gizmo's node class is taken from its **filename**, and the registration below
expects the class `Neutralizer`. Install the file as **`Neutralizer.gizmo`** (track
the version in the node label, not the filename).

### Nuke / Nuke Studio

1. Copy `Neutralizer.gizmo` to a folder on your `NUKE_PATH` (e.g. `~/.nuke`).

2. *(Optional)* Add a menu entry in `menu.py` for creating the node from scratch:

   ```python
   nuke.menu("Nodes").addCommand("Color/Neutralizer", "nuke.createNode('Neutralizer')")
   ```

   This step is only a convenience. If you work in Hiero and bring shots into Nuke
   by copy/paste (Ctrl+C / Ctrl+V) or timeline export, having `Neutralizer.gizmo` on
   `NUKE_PATH` is enough — the effect travels with the clip and Nuke resolves it with
   no menu entry required.

### Hiero / Nuke Studio soft effect

1. Keep the same `Neutralizer.gizmo` on `NUKE_PATH`.
2. Register the timeline action with a Hiero GUI-startup script. Either copy the
   provided [`register_neutralizer.py`](register_neutralizer.py) into your startup
   folder, or create the script yourself. The startup folder is
   `~/.hiero/Python/StartupUI/` for standalone Hiero, or `~/.nuke/Python/StartupUI/`
   for Nuke Studio (or `Python/StartupUI/` on a shared `NUKE_PATH`):

   ```python
   # ~/.hiero/Python/StartupUI/register_neutralizer.py
   import hiero.ui

   try:
       from PySide6 import QtWidgets
   except ImportError:
       from PySide2 import QtWidgets

   GIZMO_NAME = "Neutralizer"
   ACTION_NAME = f"foundry.timeline.effect.{GIZMO_NAME}"

   action = QtWidgets.QAction(GIZMO_NAME, None)
   action.setObjectName(ACTION_NAME)
   action.setToolTip(f"Apply {GIZMO_NAME} soft effect")
   action.setData(GIZMO_NAME)

   hiero.ui.registerAction(action)
   print(f"[Neutralizer] Registered menu item: {GIZMO_NAME}")
   ```

3. Restart. Neutralizer appears in the timeline soft-effects menu. No
   `nuke.load()` preload is required — the gizmo on `NUKE_PATH` is enough, so one
   file serves Nuke, Nuke Studio and Hiero.

For studio distribution, drop the gizmo and the startup script on a shared
`NUKE_PATH` instead of `~/.nuke`.

---

## Controls

| Knob | Soft range | Function |
|---|---|---|
| Tint | −1 … 1 | Green/magenta white-balance shift. |
| Temp | −1 … 1 | Warm/cool white-balance shift. **+Temp = warmer** (Lightroom-style convention, not Kelvin). |
| EV | −4 … 4 | Exposure in stops (folds into CDL slope as `2^EV`). |
| Contrast | 0.01 … 2 | Linear contrast around a fixed scene-linear pivot of 0.18. |
| Offset | −0.1 … 0.1 | Linear level shift, on top of the pivot-holding offset. |
| Saturation | 0.01 … 2 | ASC CDL saturation (Rec.709 luma weights). |
| Power | 0.5 … 1.5 | CDL power. Affects exact reversibility — see Limitations. |
| Invert direction | — | Switches the node to the exact inverse transform with the same parameters. The label turns red and reads "Reversed". |

Ranges are slider soft-ranges; you can type beyond them. Degenerate values are
internally guarded (slope ≥ `1e-6`, power ≥ `1e-3`, saturation clamped to
`[1e-3, 1e4]`).

---

## How it works

### White balance (Bradford LMS)

```
ACEScg → CIE XYZ (ACES white) → Bradford LMS → diagonal scaling → XYZ → ACEScg
```

The XYZ↔LMS hops use baked `ColorMatrix` values, so the **white-balance block has
no dependency on OCIO colorspace names**. (It does assume the data is ACEScg — see
Limitations.)

Temp and Tint are defined in the log domain, and their control axes are rotated
(−15°, chosen empirically) so that moving one knob stays closer to a perceptually
pure warm-cool or green-magenta shift. The per-channel scale factors collapse to
three constants:

```
R = exp(  0.2749644844 * Temp − 0.1007236068 * Tint )
G = exp(  0.1195997943 * Temp + 0.1436934128 * Tint )
B = exp( −0.3945642787 * Temp − 0.0429698060 * Tint )
```

At this point in the graph the RGB channels carry LMS components, so these are
L, M, S multipliers. The coefficients bake in a geometric-mean normalization whose
log-column sums are exactly zero, so **R·G·B ≡ 1** for any Temp/Tint: the white
balance does not change overall intensity. This is energy-neutral, not
luminance-preserving.

**Derivation (before simplification).** The three constants above are the algebraic
collapse of the log-domain model. In full, Temp and Tint are scaled into log
sensitivities, rotated by −15° in parameter space, converted to LMS scaling, then
energy-normalized:

```text
# --- constants ---
th = -15*pi/180            # rotation angle

# --- sensitivities ---
u = 0.69314718056 * Temp   # ln(2) scale
v = 0.22314355131 * Tint   # ln(1.25) scale

# --- rotated axes ---
un =  u*cos(th) + v*sin(th)
vn = -u*sin(th) + v*cos(th)

# --- LMS diagonal scaling ---
L = exp(+0.5 * un)
M = exp(vn)
S = exp(-0.5 * un)

# --- energy normalization (geometric mean) ---
n = pow(L*M*S, 1.0/3.0)

# --- final scale factors ---
R = L/n
G = M/n
B = S/n
```

Collapsing these into the closed exponential form lets the gizmo evaluate the scale
factors directly, with no intermediate knobs — which also removes any dependence on
expression evaluation order between Hiero and Nuke.

> **Honest scope of the WB model.** This is a *manual heuristic in Bradford-LMS
> space*, not a true chromatic adaptation. It does not compute source/target white
> points, does not work in Kelvin or Duv, and does not use the Planckian locus. The
> empirical −15° axis rotation is the least principled part of the model; a
> locus-derived decoupling is planned for a future version.

### CDL block

Exposure, contrast and offset are folded into a single `OCIOCDLTransform`:

```
slope      = max(contrast * 2^EV, 1e-6)
offset     = 0.18 * (1 − contrast) + offset      # contrast pivots at scene-linear 0.18
power      = max(power, 1e-3)
saturation = clamp(saturation, 1e-3, 1e4)
```

The CDL runs in the OCIO `scene_linear` role. ASC CDL saturation uses fixed
Rec.709 luma weights, so in ACEScg it is not strictly luminance-preserving.

---

## Reversibility and limitations

Neutralizer has **Direct** and **Reversed** modes. The reversed branch is the exact
node-order mirror of the forward branch with every operation inverted, driven by the
same parameters — so a Direct pass followed by a Reversed pass with identical
settings returns the original image.

Read these before relying on the invert:

- **Exact only at Power = 1 with no clamping.** At Power ≠ 1, and for negative
  scene-linear values or values near black, the round-trip deviates. ACEScg
  routinely carries small negative values, so the inverse is not bit-exact there.
- **HDR-safety and reversibility assume the CDL does not clamp to [0, 1].** This was
  verified on Nuke 15.1v10 (values up to ~1e5 invert cleanly), but it depends on the
  OCIO/Nuke build using a no-clamp ASC CDL style. On a config or build where
  `OCIOCDLTransform` clamps to [0, 1], highlights above 1.0 and negatives are
  clipped and the transform will not invert. **Verify in your environment** — see QC
  below.
- **ACEScg precondition.** The white-balance matrices are baked for ACEScg. If the
  input is a different scene-linear space (e.g. linear Rec.709), the math still runs
  and produces a wrong result *with no error*. The CDL `working_space` knob in the
  info tab only exists to rename the linear role if `OCIOCDLTransform` complains;
  changing it does **not** re-base the WB matrices.
- Not color-appearance-model aware; not intended for look design.

---

## Verifying reversibility (QC)

1. Apply Neutralizer (Direct) to a plate.
2. Add a second Neutralizer downstream, enable **invert direction**, and copy the
   same parameters.
3. Difference against the original (e.g. a Merge in `difference` mode): the result
   should be ≈ 0 across your working range, with deviations only near black, for
   negatives, or at Power ≠ 1.

Run this once per new OCIO config or Nuke version to confirm the CDL is not clamping.

---

## Dependencies and attribution

- **Stock Nuke nodes only:** `OCIOCDLTransform`, `ColorMatrix`, `Grade`, `Switch`,
  `Dot`. No third-party gizmos or plug-ins.
- The color-science constants are **standard published values, not original
  derivations:** the ACES AP1 ↔ CIE XYZ matrices and the Bradford
  chromatic-adaptation cone matrices.
- HDRI used in the screenshots: 'Shanghai Bund' by Greg Zaal, from
  [Poly Haven](https://polyhaven.com) (CC0).

---

## Versioning

The version is shown in the node label. If the white-balance math changes, ship a
new version rather than editing an existing one in place.

**Current: v0.5**

---

## License

MIT — see [LICENSE](LICENSE).

---

## Credit

Neutralizer — Alex Vaitvud
`∀x ∃f D(f,x)`
