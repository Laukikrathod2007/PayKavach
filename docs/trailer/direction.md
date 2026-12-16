# PayKavach — 2.5-Minute SaaS Product Trailer Direction

## Facts (verified from repo & live app at http://127.0.0.1:8000/)
- Product: PayKavach — "Intercept. Before It Reaches." (README.md)
- Core Problem: Authorized Push Payment (APP) scams where victims are coerced on a call into initiating valid-looking UPI/real-time payments that traditional rule engines allow. (README.md)
- Architecture: Sits between the UPI payment app and NPCI/bank switch; intercepts at 2 moments (Recipient Lookup & Payment Confirmation before MPIN). (README.md, services/engine/docs/01-system-model.md)
- Tier 1 Hot-Path ML: LightGBM GBDT evaluates 114 vectorized features in <= 15 ms, clearing 99.5% of clean payments with zero checkout friction. (README.md)
- Tier 2 Warm-Path Agents: LangGraph orchestrates 3 specialist AI agents in parallel: Intent Agent (30+ coercion/urgency patterns), Transaction Agent (Z-score, drip, round-number flags), Recipient Agent (mule patterns & 1930 registry forensics). (README.md)
- Tier 3 Cold-Path Intervention: Cognitive Dwell Gate, Voice Guardian (Deepgram), Video Avatar Aria (TruGen AI), Emergency Voice Call (Vapi AI). (README.md, apps/landing/static/index.html)
- Observability & Audit: 3D Neural Universe (/universe/), SOC Analyst Console (/dashboard/soc-console), Security Dashboard (/dashboard/), SHA-256 hash-chained audit trail (/dashboard/audit). (README.md, live UI)
- Visuals: Landing hero (apps/landing/static/index.html + uploaded screenshot): light editorial #f7f7f9 with #0b0f19 ink, #ff5a36 coral-orange, #9a7bff violet; App/SOC/Universe: deep #090b10 dark command-center with #ff5a36 / #22c55e / #ef4444 / #38bdf8 accents.

## Palette & Type
- Light chapters (Landing hero & architecture): `--bg: #f5f6f8; --fg: #0b0f19; --accent: #ff5a36; --accent-2: #9a7bff;`
- Dark chapters (Pipeline, GPay Simulator, Voice/Aria, 3D Universe, SOC, Audit, End Card): `--bg: #090b10; --fg: #f8fafc; --accent: #ff5a36; --accent-2: #9a7bff;`
- Type: `Plus Jakarta Sans Variable` (display/body) + `IBM Plex Mono` (telemetry/metrics).

## Sonic Concept
- Material: `glass` & `metal` (clean fintech UI clicks, data pulses, low sub-bass tension on scam detection, decisive lock on block).
- Key: `D minor` (focused security tension resolving to a clean lock).
- Mood shift: Calm urgency (Hook) -> Crisp precision (Architecture & ML) -> High-alert tension (Coerced transfer) -> Decisive protection (Dwell Gate & Aria) -> Confident resolution (Audit & End Card).
