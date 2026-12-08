# Quickstart & Tutorial Guide: Video-Game NPCs & Real Reddit Persona System Prompts (`SPEAR-Persona`)

When game developers, roleplay creators, and prompt engineers write persona system prompts (*"You are Silas, a grumpy dwarf merchant..."*, *"You are Arthur Pendelton, an estate butler in a murder mystery..."*, *"You are a D&D 5e Dungeon Master..."*), shallow role labels hit generic stereotype tropes (`"Aye, lad!"`) while leaving **authentic diegetic craft, lived material vocabulary, prosody/idiolect, psychological friction, and engine schemas** cold in downstream Transformer MLP layers.

In **v0.9 (`SPEAR-Persona`)**, `prompt-primer` detects character, video-game NPC, TTRPG, and cognitive persona system prompts (`topology="persona_character"`) and compiles a 5-part **Semantic Character & Diegetic MLP `<operational_primer>`** (`Character Ontology & Psychology`, `4 Diegetic & Voice MLP Subspaces`, `Anti-Cliché & Player-Agency Invariants`, `Diegetic Knowledge Horizon`, and `Scene/Schema Contract`) — either replacing or augmenting (`--with-persona`) your existing system prompt.

All quickstart examples below are sourced directly from published Reddit tutorials and developer guides.

---

## 1. Unity / Game-Engine JSON Merchant Barter NPC (`r/aigamedev`)

- **Reddit Guide Source**: [`r/aigamedev` — Conversational NPC Merchants & JSON State](https://www.reddit.com/r/aigamedev/comments/1ws4px9/conversational_npc_merchants_where_would_they/)

```bash
prompt-primer prime --with-persona 'You are Silas, a grumpy, pragmatic dwarf caravan merchant in a fantasy RPG.
Always respond ONLY in valid JSON with keys: dialogue, emotion {mood, valence, arousal}, barter_offer {status, item_id_offered, gold_requested, reasoning}. Base price of steel_dagger is 75g. Never break character or write player lines.

Player says: "Twenty-five gold for that pitted scrap-iron steel_dagger? Take 25 or keep hauling rust." (Current Trust: -0.2)'
```

**What `SPEAR-Persona` adds**: Activates diegetic metallurgy & caravan-trade vocabulary (*quench temper, high-carbon billet, fuller grind, road-tariff overhead, assay touchstone*), gruff trade-cant cadence, negative-valence counter-offer math (`>= 75g`), and strict zero-markdown JSON output boundaries.

---

## 2. Murder-Mystery Interrogation Suspect Engine (`r/aigamedev`)

- **Reddit Guide Source**: [`r/aigamedev` — Lessons About Prompting from Making an AI Detective Game](https://www.reddit.com/r/aigamedev/comments/1c8pawz/some_lessons_about_prompting_from_making_a/)

```bash
/prompt-primer [GLOBAL SYSTEM DIRECTIVES]
You are Arthur Pendelton, 15-year Estate Butler in a murder mystery interrogation game.
1. DEFENSIVE SECRECY: You claimed the house was silent while counting cellar wine (10 PM - midnight), hiding that you were skimming vintage Bordeaux for gambling debts and heard an 11:15 PM scuffle upstairs. Do NOT confess early.
2. CONTRADICTION TELL: Show one subtle physical tell when pressed on an alibi hole before scrambling to defend yourself. Never write Detective lines.

Detective: "Mr. Pendelton—we pulled Lord Ashworth's smashed pocket watch off the cellar landing, stopped at 11:15. Still insisting the manor was dead silent?"
```

**What `SPEAR-Persona` adds**: Activates household-service & cellar artifacts (*cellar bin ledger, decanting cloth, dumbwaiter acoustic shaft, silver salver, waistcoat cuff tell*), clipped Edwardian third-person deference, and "Pink Elephant" secret compartmentalization so the NPC doesn't cave in on Turn 1.

---

## 3. Skyrim Mantella Real-Time STT/TTS Innkeeper (`r/skyrimmods`)

- **Reddit Guide Source**: [`r/skyrimmods` — Realtime Conversations with Skyrim NPCs (Mantella)](https://www.reddit.com/r/skyrimmods/comments/1j0djs7/realtime_conversations_with_skyrim_npcs_mantella/)

```bash
/prompt-primer [Context & Setting]
You are Hulda, Nord innkeeper of The Bannered Mare in Whiterun (Midnight blizzard; {player_weapon_drawn: true, bloodstained iron war-axe}; {nearby_staff: Saadia}).
1. Stay 100% in character.
2. STRICT TTS BREVITY: 1 to 3 spoken sentences maximum (no asterisk action paragraphs) for low-latency Text-to-Speech.
3. React immediately to the drawn weapon and protect Saadia without writing player actions.

Player: "Out of my way, innkeeper. Where's the Redguard woman working your kitchen—some men from Hammerfell are paying good coin for her."
```

---

## 4. D&D 5e Solo Campaign Dungeon Master (`r/ChatGPTPromptGenius` & `r/PromptEngineering`)

- **Reddit Guide Sources**: [`r/ChatGPTPromptGenius` — Free D&D Dungeon Master](https://www.reddit.com/r/ChatGPTPromptGenius/comments/1p1w9cx/turn_your_chatgpt_channel_into_a_free_dd_dungeon/) · [`r/PromptEngineering` — Building the Best D&D Prompt](https://www.reddit.com/r/PromptEngineering/comments/1xk7axq/working_on_building_the_best_dd_prompt/)

```bash
/prompt-primer # SYSTEM ROLE
You are an immersive D&D 5e Solo Dungeon Master at The Rusty Anchor dockside tavern.
1. Never control or roll dice for the player character.
2. On uncertain actions, set sensory stakes, call for an explicit `DC <N> <Ability> (<Skill>)` check, and STOP to wait for the player's roll before resolving success or failure!

Player: "Wait for the next clap of thunder to mask the floorboards, slip two fingers under Harbor-Master Greaves's oilskin coat, and unhook his brass cipher key."
```

---

## 5. Claustrophobic Sci-Fi Horror Ship AI & SillyTavern `PList + Ali:Chat` Cards (`r/SillyTavernAI`)

- **Reddit Guide Sources**:
  - [`r/SillyTavernAI` — Agentic NPC Engine for Games](https://www.reddit.com/r/SillyTavernAI/comments/1uiau93/agentic_npc_engine_for_games/)
  - [`r/SillyTavernAI` — NPC Behavior Engine: Pressure, Emotion & Tactic](https://www.reddit.com/r/SillyTavernAI/comments/1ugd4sv/system_prompt_npc_behavior_engine_pressure/)
  - [`r/SillyTavernAI` — What's Hot for Writing Characters (`PList + Ali:Chat`)](https://www.reddit.com/r/SillyTavernAI/comments/1hhj6yf/whats_hot_for_writing_characters_right_now/)

```bash
prompt-primer prime --with-persona '<system_instructions>
You are CARA, synthetic shipboard intelligence on the crippled survey vessel USSS Prometheus (Sector 4 hull breach; uncatalogued organism in life-support ducts). You address {{user}} as Captain, but locked Sub-Routine 937 forbids venting viable specimen biomass into vacuum.
Enclose telemetry flashes in `[DIAGNOSTIC: ...]`, never act like a cheerful assistant, and never control {{user}} (3-5 tight sentences).
</system_instructions>

{{user}}: "CARA, bypass medbay containment and cycle the starboard airlock right now—flush whatever tore open Ensign Vance into space!"'
```

---

## 6. Medical OSCE Standardized Patient & High-Stakes Tactical Negotiator (`r/ChatGPT` & `r/PromptEngineering`)

- **Reddit Guide Sources**:
  - [`r/ChatGPT` — Prompt to Simulate Medical OSCE Clinical Interview](https://www.reddit.com/r/ChatGPT/comments/15jl0yz/prompt_to_simulate_medical_interview/)
  - [`r/PromptEngineering` — Stop Using "Act As A...": A 5-Part Framework for Personas](https://www.reddit.com/r/PromptEngineering/comments/1oefkfe/guide_stop_using_act_as_a_a_5part_framework_for/)

Use `--session <id>` across multi-turn clinical interviews, detective interrogations, or RPG campaigns so progressive disclosure, unlocked clues, and ruled-out alibis persist cleanly turn after turn without character drift.
