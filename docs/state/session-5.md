# Session 5 - Lyzr agents + SuperFlows
Status: done. Branch `session-5`.
- 3 agent specs, 4 flow YAMLs, STUDIO_SETUP.md, client (live/mock), nudge policy, simulation.
- Tests: 14 passed (offline).
- Nudge simulation (150 synthetic families, 821 heirs, seed 0, 14 days, paired bootstrap): consent rate policy 39.2% vs fixed 31.7%; lift +7.6 pp, 95% CI [5.4, 10.0]. Under an ASSUMED response model (see simulate.py), so it shows the mechanism, not a real-world effect.
- UNVERIFIED: all Lyzr endpoints, auth header, status names, flow node types (docs/research/integration_specs.md was not in this checkout).
- Owner action: verify endpoints against Lyzr docs; build flows per STUDIO_SETUP.md; set LYZR_API_KEY / LYZR_WEBHOOK_SECRET locally.
Last done: all. Next step: none.
