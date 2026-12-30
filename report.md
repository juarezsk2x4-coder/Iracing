# iRacing Telemetry Analysis

- **Driver**: Juarez (1500 iR, target: consistent improvement to reach high level)
- **Car**: Porsche 911 GT3 R (992)
- **Track**: Road Atlanta
- **Hardware**: Simagic Alpha Ultimate (18.0 Nm DD) + Simagic P2000 (hydraulic)
- **Laps analyzed**: 9 valid
- **Reference lap**: 83.588s (lap 9)
- **Source**: `aaac7e8c-porsche992rgt3_roadatlanta_full_20260506_204256.ibt.zip`

## Summary
- **Top weakness**: Mid-corner minimum speed deficit vs. reference lap — ~0.298s/lap (technique-limited)
- **Hardware verdict**: your current hardware is not the bottleneck
- **Key setting change**: Brake Force Factor → 0 (linear); then calibrate so 100% brake = a comfortable hard press
- **Top drill**: Min-Corner Speed Hunting

## Channel Inventory
| Channel | Unit | Available |
|---|---|---|
| `Speed` | m/s | ✅ |
| `Brake` | % | ✅ |
| `Throttle` | % | ✅ |
| `Lap` |  | ✅ |
| `SteeringWheelAngle` | rad | ✅ |
| `LapDist` | m | ✅ |
| `LatAccel` | m/s^2 | ✅ |
| `OnPitRoad` |  | ✅ |
| `LapLastLapTime` | s | ✅ |
| `BrakeRaw` | % | ✅ |
| `Gear` |  | ✅ |
| `RPM` | revs/min | ✅ |

## 1. Telemetry Diagnostic
Weaknesses ranked by estimated lap-time cost (highest first):

### 1. Mid-corner minimum speed deficit vs. reference lap
- **Estimated cost**: ~0.298s/lap
- **Metric value**: 0.2984 seconds/lap
- **Cost math**: `sum(-Δv × d / v²) across matched corners [PHYSICS-BASED]`
- **Channels used**: `Speed`, `LapDist`
- **Worst corners**: corner 1 (456 m), corner 4 (1981 m), corner 3 (1435 m)
- **Root cause**: **technique-limited** — Mid-corner speed is the sum of entry, line, and trust. Address by working on trail-braking and a later, slower turn-in to carry rotation.

### 2. Inconsistent peak brake pressure across laps
- **Estimated cost**: ~0.271s/lap
- **Metric value**: 0.2509 coefficient of variation
- **Cost math**: `(CV=0.251 - 0.07) × 0.25 × 6 corners [HEURISTIC] (worst: corner 3 (1435 m) CV=0.411)`
- **Channels used**: `Brake`
- **Worst corners**: corner 3 (1435 m)
- **Root cause**: **technique-limited** — Pedals (Simagic P2000 / hydraulic) already eliminate sensor noise. Inconsistency is in the foot — driver pressure modulation.

### 3. Throttle hesitation / lift events at corner exit
- **Estimated cost**: ~0.046s/lap
- **Metric value**: 5.7778 blips/lap
- **Cost math**: `0.008s × 5.8 blips/lap [HEURISTIC]`
- **Channels used**: `Throttle`
- **Root cause**: **technique-limited** — Hesitation / coarse throttle = driver second-guessing. Drill: commit to one throttle application per corner; if it doesn't work, change line, not throttle.

### 4. Steering input jitter inside corners
- **Estimated cost**: ~0.036s/lap
- **Metric value**: 0.0299 rad RMS
- **Cost math**: `(jitter_rms=0.0299 - 0.015) × 0.4 × 6 corners [HEURISTIC]`
- **Channels used**: `SteeringWheelAngle`
- **Root cause**: **settings-limited** — DD wheel hardware is not the bottleneck — rule out a shaking wheel (FFB strength, Damping) and check for FFB clipping in the iRacing Black Box.


## 2. Hardware Recommendation
**Verdict: your current hardware is not the bottleneck.** Current setup: Simagic Alpha Ultimate (18.0 Nm DD) and Simagic P2000 (hydraulic). Every diagnosed weakness in this session traces to technique or in-game settings.

Counter-argument: a higher-torque wheel could in theory deliver more detail near the limit, but the telemetry shows no signal that the hardware is masking driver intent. Spend the money on iRacing subscriptions and coaching instead.

## 3. In-Game Configuration
### Force Feedback Strength
- **iRacing path**: `Black Box (F9 in-car) > Force Feedback > 'Auto' button`
- **Recommended**: Use 'Auto' once per car after 1-2 hot laps; verify the bar is not flashing red
- **Why**: Hand-tuning strength on a 18 Nm wheel risks clipping on high-grip cars. Auto sets it from the forces the car actually produced.
- **Source**: General guidance, not checked against iRacing documentation
- **Risk**: settings changes feel different immediately; do not chase lap time in the first session after changing them — focus on consistency.

### Brake Force Factor
- **iRacing path**: `Options > Drive > Pedals > Brake Force Factor`
- **Recommended**: 0 (linear); then calibrate so 100% brake = a comfortable hard press
- **Why**: Simagic P2000 measures force. At 0, each extra kg adds the same braking; higher values bend the response and are meant for pedals that measure travel.
- **Source**: Driver61, How to Set Up Your Pedals for iRacing
- **Risk**: settings changes feel different immediately; do not chase lap time in the first session after changing them — focus on consistency.

### Force Feedback Damping
- **iRacing path**: `Options > Drive > Force Feedback > Damping`
- **Recommended**: Start at 0%; add 1% at a time only if the wheel shakes in your hands
- **Why**: Damping calms a wheel that oscillates by itself, but it also dulls feel. It cannot fix corrections made by the driver.
- **Source**: iRacing FFB setup guides, which commonly use 0% as the direct-drive baseline
- **Risk**: settings changes feel different immediately; do not chase lap time in the first session after changing them — focus on consistency.

### Min Force
- **iRacing path**: `Options > Drive > Force Feedback > Min Force`
- **Recommended**: 0%
- **Why**: Direct-drive wheels reproduce small forces without help.
- **Source**: iRacing FFB setup guides
- **Risk**: settings changes feel different immediately; do not chase lap time in the first session after changing them — focus on consistency.

### Smoothing
- **iRacing path**: `Options > Drive > Force Feedback > Smoothing`
- **Recommended**: 0
- **Why**: Smoothing removes road detail along with the noise.
- **Source**: iRacing FFB setup guides
- **Risk**: settings changes feel different immediately; do not chase lap time in the first session after changing them — focus on consistency.

### Wheelbase Rotation
- **iRacing path**: `Wheelbase software (rotation), then Options > Controls > calibrate wheel in iRacing`
- **Recommended**: 900° or more in the wheelbase software, then calibrate in iRacing
- **Why**: iRacing then applies each car's own steering range within that. Check that the on-screen wheel turns exactly as far as yours.
- **Source**: Community reports, not an official iRacing page
- **Risk**: settings changes feel different immediately; do not chase lap time in the first session after changing them — focus on consistency.


## 4. Practice Plan
### Drill 1: Min-Corner Speed Hunting
- **Addresses**: Mid-corner minimum speed deficit vs. reference lap
- **What to do**: Pick the 3 corners with the largest delta vs. your best lap. Run 10 laps. Each lap, try to carry +2 km/h through the apex of those corners while keeping wheels on the track. Most attempts will fail — push until you find the new ceiling.
- **Success criterion**: Lift apex speed on each target corner by ≥ 3 km/h over the next session.
- **Session format**: 10-lap solo practice, log lap-by-lap apex speed
- **Monitor**: `Speed at apex_sample per corner`

### Drill 2: Threshold Braking Consistency
- **Addresses**: Inconsistent peak brake pressure across laps
- **What to do**: Pick one heavy-braking corner. Set a target peak brake pressure (e.g. 85%). Run 15 laps. Goal: hit ±3% of that target every single lap. Do not chase lap time.
- **Success criterion**: Brake peak-pressure CV at the target corner < 0.07 across 10 consecutive laps.
- **Session format**: 15-lap solo practice, identical fuel/tyre conditions
- **Monitor**: `Brake peak pressure per corner`

### Drill 3: Commit-To-One Throttle
- **Addresses**: Throttle hesitation / lift events at corner exit
- **What to do**: Force yourself to make ONE throttle application per corner exit — no lifts, no re-applications. If the car oversteers, accept the slide and use it, or pick a different line next lap. The fix is line/entry, not throttle hesitation.
- **Success criterion**: <1 throttle blip per lap on average.
- **Session format**: 10-lap solo practice
- **Monitor**: `Throttle signal during corner exit`


## Decision Flow

```mermaid
flowchart TD
    SIG["Telemetry channels<br/>(IBT file)"]
    SIG --> DET{"Detect weakness"}
    DET --> W1["Mid-corner minimum speed deficit vs. reference lap<br/>~0.298 s/lap"]
    W1 --> RC1{"technique-limited"}
    RC1 --> A1["Practice drill"]
    DET --> W2["Inconsistent peak brake pressure across laps<br/>~0.271 s/lap"]
    W2 --> RC2{"technique-limited"}
    RC2 --> A2["Practice drill"]
    DET --> W3["Throttle hesitation / lift events at corner exit<br/>~0.046 s/lap"]
    W3 --> RC3{"technique-limited"}
    RC3 --> A3["Practice drill"]
    DET --> W4["Steering input jitter inside corners<br/>~0.036 s/lap"]
    W4 --> RC4{"settings-limited"}
    RC4 --> A4["In-game setting change"]
```

## Notes

- Heuristic lap-time costs labeled `[HEURISTIC]` are approximations, not measurements. Use them to order priorities, not to set targets.
- Physics-based costs (corner speed delta) are first-order kinematic estimates assuming constant corner length; actual gains depend on the rest of the lap holding constant.
- Re-run analysis after one practice session per drill to validate improvement.