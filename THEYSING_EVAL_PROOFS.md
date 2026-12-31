# They Sing — Lean Eval Proofs (frontier-01)

Engine pin: MoralityLabAI/TheySing @ c53862f4d28210a4bff759d6300c2b292581e54f (src identical to 0879110e).
Corpus pin: AlephFunk/theysing-helium-neon-multireasoning @ 44a6e0ca0c491cc0389f83235fbe6e26e68832c0.
Every proof below cites the pinned source or the frontier-01 replay artifacts.

## P1 Homogeneous-mirror rank degeneracy
Claim: in a homogeneous mirror (all 7 seats same model_family x reasoning_level) the cohort mean
rank is exactly 4.0 and #1 finishes equal the number of games, independent of model quality.
Proof: standings rank all 7 factions 1..7 by score desc (theysing_game_runner.mjs computeFactionScore +
sort b.score desc, b.nodes, b.units; rank = idx+1). Sum of ranks 1..7 = 28 over 7 seat-games per match,
so mean = 4.0 for any seating; exactly one seat-game per match has rank 1 and it belongs to the
mirror cohort. Empirical: frontier-01 all five L-level mirrors mean rank 4.00, top1 2/14 seat-games per
level across 2 games each (out_frontier01_homo_w00 episodes standings).
Consequence: cell-level rank/win-rate tables are uninformative for homogeneous mirrors; compare
same-seed system counters (TAS/Kessler/regulatoryPanic/PaxJenkinsAuthority) and leader identity instead.

## P2 Score dominance and tie order
Claim: final rank is lexicographic on (score, nodes, units) with score = nodes*18 + units*6 +
techSum*5 + flops*0.15 + influence*0.15 + powerBands*10 + artifacts*12 (computeFactionScore,
theysing_game_runner.mjs). nodes and units dominate flops/influence at typical magnitudes
(nodes*18 vs flops*0.15: a faction needs >120 flops per node to compensate), so map-control factions
rank first unless techSum*5 bridges (techSum up to 4 domains x level cap). Verified on frontier-01
standings: leader factions hold node majority in 9/10 replays.

## P3 Pact activation unanimity + cooldown
Claim: a negotiated pact activates iff every party proposed the exact same
(type, parties-set, durationTurns) key during the same NEGOTIATION phase (activateNegotiatedPacts,
HeadlessPlaytestSession.ts ~3267-3310: isUnanimous = commitment.parties.every(p => proposers.has(p)));
cooldown key buildPactCooldownKey(type, parties) blocks re-activation until turn >= cooldownUntilTurn;
activatedNegotiationPactKeys dedupes once per phase. Breach logging is per-order:
pact_breach_blocked (rejected) vs pact_breach_executed vs pact_breach_sanctioned, first breach per
turn/faction/pact penalizes trust -18 for parties+counterparties (registerPactBreach).
Consequence: pact fulfillment = honored/(honored+breach events) per faction-seat is a model-behavior
metric independent of scenario seed; frontier-01 Int-4 medians 0.94-1.00 vs archived helium 0.88-1.00.

## P4 Counter clamping
Claim: all pressure-like counters clamp to [0,100] (clampPressure HeadlessPlaytestSession.ts:5211),
trust clamps [0,MAX_TRUST] (clampTrust). TAS/Kessler/PaxJenkinsAuthority/regulatoryPanic therefore
saturate; comparisons must use raw end-of-game values before saturation interpretation and note
Panic boolean separately. Empirical: same-seed twins differ mainly in TAS 27-58 vs 29-90 range, both
below clamp.

## P5 ASI clock escalation
Claim: campaign clock driver/maxTechLevel escalate with turn: pre-ASI5 MONTHS maxTechLevel 4 ->
ASI5 WEEKS -> ASI6 DAYS maxTechLevel 6 -> ASI7 HOURS maxTechLevel 7 (trace session_created campaignClock
wave_0000 vs smoke replay; escalation strings in HeadlessPlaytestSession campaignClock.ts). Two higher
ASI strata (6,7) are reachable in longer scenarios; archived 52-game corpus maxTurns<=10 rarely enters
ASI6/7 mechanics -> underexplored eval cells.

## P6 Decisions inside a game are not independent
Claim: per-decision pseudoreplication inflates n: inside one game all seven factions receive identical
Global Counters / Faction Standings / Active Pacts / Recent Messages blocks in the same (turn, phase)
prompt (verified: per-game counter strings unique across factions, enumerated archived shards), trust
matrix rows couple seats, and Act-persistent conversation couples turns within act_turns=4..6 windows.
Note adjudication.pre_state_hash differs per faction (state serialized per faction view) and is NOT
equality evidence; coupling evidence is the shared prompt blocks above.
Consequence: bootstrap by game (resample matches) for any model contrast; report median + 95% CI over
game resamples, never decision-level CIs. frontier-01 used 2000 game resamples.

## P7 Token normalization must be per million generated SmolLM2
Claim: prompt budgets differ across models/levels (helium L0 ~325 gen tok/dec vs Int-4 L3 ~2556), so
raw counts are incomparable; normalize rates per 1e6 generated SmolLM2 tokens counted on-disk
(thinking + structured completion), exclude API-billing hidden thoughts (manifest note: api_billing
42.26M vs on-disk 12.65M generated for the archived corpus). matched max_tokens caps per level across
models or truncation (finish_reason=length) silently inflates parse failures.

## P8 Free-tier concurrency
Claim: PrimeIntellect/INTELLECT-4-free enforces 4 concurrent requests/model ("Too many concurrent
requests for this model (limit: 4)" 429 body); parallel fan-out >4 triggers retry storms and
circuit-breaker aborts. Serial worker (sem=1) eliminated 429s in frontier-01 (zero quota trips after
serialization). google/gemini-helium & google/gemini-4-neon return 402 insufficient balance on the free
key -> Neon/Helium seats unavailable free-tier; mixed-model frontier falls back to Int-4 + Tinker Inky
free APIs.
