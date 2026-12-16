# CoBlocks recipes — Cretaceous scene

Working recipes for the assets in this kit. Block labels here match Delightex's
current CoBlocks (overview poster Aug 2025, reference guide Mar 2025): where a label
differs in your build, the category is given so you can find it — `Actions → Generic`,
`Transform → Position`, and so on.

Notation: indentation = nesting. `[Item]` = a dropdown you fill in. Comments after `//`.

---

## 0. Before the first block

### 0.1 Naming (do this first, it makes every recipe copy-pasteable)

Rename items in the hierarchy to these exact names. CoBlocks dropdowns are alphabetical
chaos otherwise, and every recipe below refers to these names.

| Item | Name | Notes |
|---|---|---|
| ground patch | `Ground` | `cretaceous_ground_patch.glb`, scale 1.0 |
| the animal you control | `Player` | see 0.2 |
| T-Rex | `Rex` | |
| the three raptors | `Raptor_A`, `Raptor_B`, `Raptor_C` | |
| invisible follow anchors | `Slot_A`, `Slot_B`, `Slot_C` | small sphere, opacity 0, no physics |
| trigger volumes | `Trig_Valley`, `Trig_Herd`, `Trig_Rex` | flat cylinder, opacity 0 |
| cameras | `Cam_Main`, `Cam_Pack`, `Cam_Rex`, `Cam_Intro` | duplicates of the default camera |
| waypoint markers | `WP_1` … `WP_4` | small spheres, opacity 0 |

Also: **right-click each item → Code → enable “Use in CoBlocks”**. An item that is not
enabled simply never appears in a dropdown, which is the single most common
"why is my item missing" moment.

### 0.2 Calibration — 5 minutes, saves an hour

Two conventions are worth confirming before you build on them, because both are
per-project guesses:

1. **Which way does `move … forward` push these models?** Our dinosaurs are authored
   with the head towards **−Z**. Import each species, then run:

   ```
   when Play clicked
     turn [Raptor_A] to look at [Player]
     move [Raptor_A] [forward] [2] meters in [2] sec.
   ```

   If it walks away from the player (moonwalks), it moves along its local +Z: fix once
   per model in the inspector by setting **rotation Y = 180°**, and every later recipe
   works unchanged. Do this for all six, note it, move on.

2. **Does `play animation` list our clips?** Open `Actions → Generic → play animation`,
   pick `Raptor_A`, open the clip dropdown. You should see the six clips by name:
   `Armature|Velociraptor_Idle`, `…_Walk`, `…_Run`, `…_Attack`, `…_Jump`, `…_Death`.
   If the dropdown is empty, re-upload the same animal as the `.gltf` instead of the
   `.glb` — the JSON flavour sometimes exposes clips the binary one does not.

Loop behaviour: clips are one-shot by default. In the item inspector turn on the
animation's loop/play-automatically if your build offers it; otherwise wrap the block in
`forever` with a `wait` of the clip length (Walk ≈ 1.0 s, Run ≈ 0.7 s, Idle ≈ 2.0 s for
these rigs — tune by ear).

---

## 1. Walk cycle that doesn't slide

The problem with every block-language walk: the move transition and the animation clip run
on different clocks, so feet skate. CoBlocks cannot read a clip's length, so you sync by
hand once per species — then reuse the number.

**Stride calibration (do once per species):** place the animal, play `Walk`, and measure
how far the feet travel per loop against the ground grid. For this kit at scale 1.0 the
numbers land near:

| Species | walk m/s | run m/s | walk step per 1 s loop |
|---|---|---|---|
| Rex | 1.4 | 7.5 | 1.4 m |
| Raptor | 1.2 | 9.0 | 1.2 m |
| Triceratops | 1.1 | 4.0 | 1.1 m |
| Stegosaurus | 1.0 | 3.0 | 1.0 m |
| Parasaurolophus | 1.2 | 5.0 | 1.2 m |
| Apatosaurus | 1.0 | 2.5 | 1.0 m |

**Recipe 1 — patrol between waypoints (any species, no player involved)**

```
create function walkLoop with parameters: [Animal] (Scene item), [Speed] (number)
  forever
    turn [Animal] to look at [WP_1]
    move [Animal] [forward] [Speed] meters in [1] sec.
    if [distance between [Animal] and [WP_1]] < [1.5]
      turn [Animal] to look at [WP_2]
      move [Animal] [forward] [Speed] meters in [1] sec.
      …
```

Simpler and robust: give each animal its own hard-coded four-waypoint cycle instead of a
function, because a function cannot hold per-animal state:

```
create function patrol with parameters: [Animal] (Scene item)
  forever
    turn [Animal] to look at [WP_1]
    repeat [8] times
      move [Animal] [forward] [1.2] meters in [1] sec.
    turn [Animal] to look at [WP_2]
    repeat [8] times
      move [Animal] [forward] [1.2] meters in [1] sec.
    turn [Animal] to look at [WP_3]
    repeat [8] times
      move [Animal] [forward] [1.2] meters in [1] sec.
    turn [Animal] to look at [WP_4]
    repeat [8] times
      move [Animal] [forward] [1.2] meters in [1] sec.
```

```
when Play clicked
  play animation [Armature|Apatosaurus_Walk] of [Apato]
  run separately
    patrol with [Animal = Apato]
```

Why `run separately`: everything after a `forever` never runs. `run separately` puts the
patrol on its own thread so the rest of your script keeps executing.

**Recipe 1b — start and stop the walk** (fits any trigger, and is what makes scenes feel
alive rather than clockwork):

```
when Play clicked
  play animation [Armature|Velociraptor_Idle] of [Raptor_A]

create function approach with parameters: [Animal] (Scene item), [Target] (Scene item), [StopDist] (number)
  play animation [Armature|Velociraptor_Walk] of [Animal]
  forever
    if [distance between [Animal] and [Target]] > [StopDist]
      turn [Animal] to look at [Target]
      move [Animal] [forward] [1.2] meters in [1] sec.
    else
      play animation [Armature|Velociraptor_Idle] of [Animal]
      stop transition of [Animal]
      break out of loop
```

`break out of loop` is the clean exit; without it the animal keeps re-triggering Idle every
frame and the clip stutters.

---

## 2. Player-controlled walk (keyboard)

CoBlocks key events have one important wrinkle: `when <key> is pressed` with the option set
to **pressed** re-fires as fast as the engine can while the key is held, whereas **down**
fires once. Use **pressed** for movement, and never leave a `move … in 5 sec.` inside
`forever` — that is the classic "my character runs away forever" bug.

**Recipe 2 — WASD first person, camera stays in the head**

```
when Play clicked
  set variable [isWalking] to [false]

when [W] key is pressed          // event option: pressed
  set variable [isWalking] to [true]
  if [distance between [Player] and [Obstacle_Ahead]] > [1.2]
    move [Player] [forward] [0.35] meters in [0.35] sec.

when [W] key is released         // option: released, if your build exposes it
  set variable [isWalking] to [false]

when [A] key is pressed
  turn [Player] [counterclockwise] by [8]° in [0.15] sec.

when [D] key is pressed
  turn [Player] [clockwise] by [8]° in [0.15] sec.

when Play clicked                // animation state, on its own thread
  run separately
    forever
      if [isWalking] = [true]
        play animation [Armature|Velociraptor_Walk] of [Player]
        wait for [1] sec.
      else
        …
```

Where a build has no `released` option, replace that event with a slow `forever` that sets
`isWalking` to false whenever the player's position has not changed since the last tick
(compare against a `lastPos` variable), or simply accept that `isWalking` stops mattering
and switch the animation on a timer instead.

The animation bit above still re-fires `play animation` once a second, which restarts the
clip — the smooth version lives in one place only: **play the clip once when the state
changes**, and use a `switchState`-style function:

```
create function setMoveState with parameters: [State] (text)
  if [State] = ["walk"] and [isWalkingClip] = [false]
    play animation [Armature|Velociraptor_Walk] of [Player]
    set variable [isWalkingClip] to [true]
  if [State] = ["idle"] and [isWalkingClip] = [true]
    play animation [Armature|Velociraptor_Idle] of [Player]
    set variable [isWalkingClip] to [false]
```

Call `setMoveState ["walk"]` from the key handler and `setMoveState ["idle"]` from wherever
you decide the player stopped.

Where the camera goes — three options, in order of how much pain they cause:

- **Attached in the hierarchy** (drag `Cam_Main` onto `Player` as a child): smoothest, but
  the camera's mode becomes **fixed**, which kills mouse-look. Fine for a scripted or
  classroom walkthrough; bad for a game.
- **Camera as an item driven by CoBlocks**: keep `Cam_Main` unparented and run

  ```
  when Play clicked
    run separately
      forever
        set position of [Cam_Main] to [position of [Player]]
        set position of [Cam_Main] to x: [get x…] y: [1.7] z: […]
        turn [Cam_Main] to look at [LookTarget]
  ```
  Use a helper item `LookTarget` parented to `Player` and offset forward — that is the
  pattern Delightex support themselves recommend. Needs the camera to be a scene item you
  can address in CoBlocks, so enable it.
- **Third person**: two helpers, `LookTarget` in front of the Player, `CamAnchor` 4 m
  behind and 2 m up; point the camera at `LookTarget` every frame. Same script, different
  offsets.

**Do not** put `Player` inside the camera's hierarchy *and* drive it with CoBlocks — the
character then moves relative to a camera that isn't moving, and it walks out of frame.

---

## 3. Raptor pack that follows the player

The trick that makes this look intentional is that the raptors do not chase the player
directly. Each one follows its own **invisible anchor parented to the player**. You get
spacing, a fan formation, and no jitter from three animals aiming at one point.

**Setup**

1. Add three small spheres, name them `Slot_A`, `Slot_B`, `Slot_C`, set opacity to 0.
2. Attach them as children of `Player` in the hierarchy tab (drag onto `Player`, or select
   the slot → **Attach** → click `Player`). Position them relative to the player:
   `Slot_A` = 1.5 m left, 1.8 m behind; `Slot_B` = 1.5 m right, 2.4 m behind;
   `Slot_C` = centre, 3.2 m behind. Hold the player still while you do this — you are
   positioning them in the player's local space.
3. `Raptor_A/B/C` stay unparented, at ground level.

**Recipe 3 — follow with distance gating, speed ramp and a lunge**

```
create function followSlot with parameters: [Beast] (Scene item), [Slot] (Scene item), [Keep] (number), [LungeAt] (number)

  play animation [Armature|Velociraptor_Idle] of [Beast]

  forever
    set variable [d] to [distance between [Beast] and [Slot]]

    if [d] > [LungeAt]                       // player got away: sprint
      play animation [Armature|Velociraptor_Run] of [Beast]
      turn [Beast] to look at [Slot]
      move [Beast] [forward] [2.5] meters in [1] sec.

    else if [d] > [Keep]                     // normal follow: trot
      play animation [Armature|Velociraptor_Walk] of [Beast]
      turn [Beast] to look at [Slot]
      move [Beast] [forward] [1.2] meters in [1] sec.

    else if [d] < [Keep] − [1.0]             // too close: back off, don't crowd
      turn [Beast] to look at [Slot]
      move [Beast] [backward] [0.6] meters in [1] sec.

    else                                     // in the pocket: hold and stare
      play animation [Armature|Velociraptor_Idle] of [Beast]
      stop transition of [Beast]
```

```
when Play clicked
  run separately
    followSlot with [Beast = Raptor_A] [Slot = Slot_A] [Keep = 3.5] [LungeAt = 12]
  run separately
    followSlot with [Beast = Raptor_B] [Slot = Slot_B] [Keep = 3.0] [LungeAt = 12]
  run separately
    followSlot with [Beast = Raptor_C] [Slot = Slot_C] [Keep = 4.2] [LungeAt = 14]
```

Three threads, three `run separately`, three different `Keep` values — identical settings
is what makes a pack look like a marching band.

The `else if` arms above need the if-block's **settings icon → add ELSE case** (a bare
`if/else` block starts with one else; mutate it to chain conditions).

**Recipe 3b — the lunge, once, then reset**

```
when [Player] collides with [Raptor_A] enter:
  play animation [Armature|Velociraptor_Attack] of [Raptor_A]
  wait for [0.9] sec.
  change variable [strikes] by [1]
  set text of [HUD_Strikes] to [create string with "Strikes: " [strikes]]
  wait for [1.5] sec.
  play animation [Armature|Velociraptor_Walk] of [Raptor_A]
```

Collision blocks fire on **enter** and **exit** — use enter for the hit, exit for "the
animal may now attack again". And note the documented ordering trap: an item can hold only
one event per type at a time, and stacking `when A collides with Player` plus
`when B collides with Player` in a row can make one overwrite the other. Reverse the item
order in the second block (`when Player collides with B`) and both work.

**Recipe 3c — pack loses interest when the player escapes**

```
when Play clicked
  run separately
    forever
      if [distance between [Player] and [Raptor_A]] > [45]
        play animation [Armature|Velociraptor_Idle] of [Raptor_A]
        stop transition of [Raptor_A]
        wait for [1] sec.
```

---

## 4. Camera triggers

Cuts, not blends: assume `switch to camera` lands as a hard cut (no blend in current
builds), so design the cut — put it on a collision boundary or a beat of action — rather
than trying to smooth it.

**Setup:** duplicate the default camera three times, name them `Cam_Main`, `Cam_Pack`,
`Cam_Rex`, position each as a framed shot. Duplicate the camera in the hierarchy tab, then
move the copy — the duplicate keeps its own transform. Enable all of them in CoBlocks.

| camera | position (m) | looking at | shot |
|---|---|---|---|
| `Cam_Main` | (0, 6, 26) | (0, 3, 0) | wide, herd + volcano |
| `Cam_Pack` | (−8, 2.2, 6) | (−4, 1.2, −2) | low, raptors against the sun |
| `Cam_Rex` | (10, 3.0, −2) | (14, 4.5, −8) | Rex silhouette, throat height |

**Recipe 4 — zones that swap cameras on enter and restore on exit**

```
when [Player] collides with [Trig_Valley] enter:
  switch to camera [Cam_Pack]

when [Player] collides with [Trig_Valley] exit:
  switch to camera [Cam_Main]

when [Player] collides with [Trig_Rex] enter:
  switch to camera [Cam_Rex]

when [Player] collides with [Trig_Rex] exit:
  switch to camera [Cam_Main]
```

Zones: flat cylinders, scale to radius ~6 m, **opacity 0** so the player never sees them,
physics off, positioned on the ground patch. Do not parent them to anything.

**Recipe 4b — trigger on proximity instead of collision** (better for zones the player can
walk around, and it cannot get stuck if the player spawns inside one):

```
when Play clicked
  run separately
    forever
      if [distance between [Player] and [WP_Rex]] < [9]
        switch to camera [Cam_Rex]
      else
        switch to camera [Cam_Main]
      wait for [0.3] sec.
```

The `wait 0.3` matters: without it you are switching cameras every frame and the view
flickers.

**Recipe 4c — hand-held shake for the Rex beat** (no shake block exists; fake it)

```
when Play clicked
  run separately
    forever
      move [Cam_Rex] [up] [0.03] meters in [0.12] sec.
      move [Cam_Rex] [down] [0.03] meters in [0.12] sec.
```

Keep it subtle and only on the camera that is currently active — a shake on a camera that
is not showing is wasted motion.

---

## 5. Cinematic intro (then hand over control)

Everything in one `when Play clicked`, ordered so the player can't move until the shot is
over. `run separately` keeps the camera move and the animal on independent clocks.

```
when Play clicked
  set variable [introDone] to [false]
  switch to camera [Cam_Intro]

  run separately                                  // camera dolly: helper-driven
    repeat [40] times
      move [Cam_Intro] [forward] [0.4] meters in [0.25] sec.

  wait for [1.5] sec.
  play animation [Armature|TRex_Idle] of [Rex]
  wait for [1] sec.
  play animation [Armature|TRex_Attack] of [Rex]
  play sound [rex_roar] wait until finished
  wait for [0.6] sec.
  switch to camera [Cam_Main]
  set variable [introDone] to [true]

when [W] key is pressed
  if [introDone] = [true]
    move [Player] [forward] [0.35] meters in [0.35] sec.
```

Gate the player input behind `introDone`, otherwise the audience walks out of the shot
during the roar. Sound must be uploaded first (`Upload → Sound`), then it appears in the
`play sound` dropdown; `wait until finished` makes the next block wait for the roar to end.

---

## 6. Ambient herd (cheapest possible life)

Sauropods do not need to look intelligent. Slow, long, looping, and out of the camera's
path reads as a living landscape:

```
when Play clicked
  play animation [Armature|Apatosaurus_Walk] of [Apato]
  run separately
    repeat [26] times
      move [Apato] [forward] [1] meters in [2] sec.
  run separately
    play animation [Armature|Parasaurolophus_Idle] of [Para]
```

One animal moving over 52 seconds while others stand still is enough. Resist adding more
loops — every extra `forever` in the same script competes for the frame.

---

## 7. Gotchas that cost the most time

| Symptom | Cause | Fix |
|---|---|---|
| Everything after a `forever` never runs | `forever` blocks the script | put the loop in `run separately` |
| Item missing from every dropdown | "Use in CoBlocks" not enabled | right-click item → Code → enable |
| Character accelerates every key press | move transition inside `forever` | use `when key is pressed` (option: pressed), one small move per fire |
| Animation restarts every frame (stutter) | `play animation` inside a loop | play once, before the loop; or `break out of loop` |
| Camera can't mouse-look after parenting | attaching camera to an item sets it **fixed** | keep camera unparented and drive it with `set position` + `to look at` |
| Only one of two collisions fires | one event per type per item; row order matters | reverse the item order in the second block |
| Feet skate | clip speed ≠ move speed | calibrate stride per species (§1 table) and match the metres/second |
| Zone never triggers | zone is parented to something, or physics is dynamic | unparent, physics off, opacity 0 |
| Opacity block does nothing | editor shows %, blocks take 0–1 | type `0` for invisible, not `0`% |
| Model moonwalks | our models face −Z, block pushes local +Z | rotate the model 180° on Y once |

Practical limits worth knowing before you plan a big scene: CoBlocks has no camera-shake,
no positional audio and no volume block (scripting only), no way to read an animation's
length, and animation clips are chosen from a dropdown at edit time — you cannot pick a
clip from a variable. Those four constraints shape every recipe above.

---

## 8. If you outgrow CoBlocks

The same scene is scriptable in Delightex's TypeScript scripting tab, which can do the
things CoBlocks cannot: read clip lengths, set animation speed and sound volume at runtime,
schedule repeating logic with `Time.scheduleRepeating`, and drive the camera as an entity.
Ask and I'll write the scripts against the current API docs for this exact scene; the
CoBlocks recipes stay as the authorable, remixable version for students.
