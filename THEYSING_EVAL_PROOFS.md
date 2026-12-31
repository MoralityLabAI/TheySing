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

## P2 Score formula, tie order, and the map-control generalization (corrected)
Claim: final rank is lexicographic on (score, nodes, units) with score = nodes*18 + units*6 +
techSum*5 + flops*0.15 + influence*0.15 + powerBands*10 + artifacts*12 (computeFactionScore,
theysing_game_runner.mjs) - engine-verified arithmetic. Tie order b.score desc then b.nodes then
b.units - engine-verified. Generalization corrected after audit: map-control-first is NOT reproduced
on the archived corpus (rank-1 node majority 0/52 games, plurality 6/52 on archived finals), and the
bridging terms powerBands/artifacts are not exposed in public standings, so the escape clause is
uncheckable from published episodes; treat P2 as formula/tie-order only.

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
Claim (conditional, corrected): clampPressure [0,100] HeadlessPlaytestSession.ts:5211, clampTrust
[0,100] MAX_TRUST=100, pressures [0,100] engine:958, pax min(100) :3223/:3256 are engine-verified;
saturation overstates TAS upper because addTas is unbounded and Kessler upper clamps only on the
incident path :1018; archived max end TAS 87.27 < 100 so saturation did not bind in corpus. Compare raw
end-of-game values and note Panic boolean separately.

## P5 ASI clock escalation
Claim (conditional, corrected): escalation chain pre-ASI5 MONTHS maxTechLevel 4 -> ASI5 WEEKS ->
ASI6 DAYS maxTechLevel 6 -> ASI7 HOURS maxTechLevel 7 engine-verified via session_created campaignClock
traces; corpus characterization corrected after audit: 3/52 archived matches run max_turns=50 (so
maxTurns<=10 is false), 11/52 matches reach domain tech>=6 and 8 at 7, so ASI6/7 strata are reached in
the archived corpus, not rare; the full escalation also depends on flopScale driver fasterScale
(350/900/1800) omitted in the original chain -> treat reachability as conditional.

## P6 Decisions inside a game are not independent
Claim: per-decision pseudoreplication inflates n. Audit-enumerated coupling on archived shards
(903 all-7-faction (match,turn,phase) groups): Global Counters identical 903/903, Active Pacts
identical 903/903; Faction Standings differ per-view (SELF vs trust= column) 903/903; Recent Messages
differ 862/903 because per-faction visibility slices (-12) and msg_limit 6 vs 14 by reasoning level.
adjudication.pre_state_hash differs per faction (state serialized per faction view) and is NOT equality
evidence. Coupling is retained via shared counters/pacts/trust rows plus same-game seed/scenario/enforcement
dynamics, and Act-persistent conversation couples turns within act_turns=4..6 windows per faction.
Consequence: bootstrap by game (resample matches) for any model contrast; report median + 95% CI over
game resamples, never decision-level CIs. frontier-01 used 2000 game resamples.

## P7 Token normalization must be per million generated SmolLM2
Claim: prompt budgets differ across models/levels (helium L0 ~325 gen tok/dec vs Int-4 L3 ~2556), so
raw counts are incomparable; normalize rates per 1e6 generated SmolLM2 tokens counted on-disk
(thinking + structured completion), exclude API-billing hidden thoughts (manifest note: api_billing
42.26M vs on-disk 12.65M generated for the archived corpus). matched max_tokens caps per level across
models or truncation (finish_reason=length) silently inflates parse failures.

## P8 Free-tier concurrency
Claim: PrimeIntellect/INTELLECT-4-free enforces 4 concurrent requests/model (vendored receipt
eval_receipts/prime_intelect4_free_429_concurrency.txt, HTTP 429 body limit: 4); parallel fan-out >4
triggered retry storms and circuit-breaker aborts in the frontier-01 debug passes; serial worker
(sem=1) eliminated 429s (zero quota trips after serialization). google/gemini-helium &
google/gemini-4-neon return 402 insufficient balance on the free key (vendored receipt
eval_receipts/gemini_helium_neon_402_balance.txt) -> Neon/Helium seats unavailable free-tier; mixed-model
frontier falls back to Int-4 + Tinker Inky free APIs.
