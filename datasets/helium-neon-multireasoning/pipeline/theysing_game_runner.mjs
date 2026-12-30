/**
 * Real compiled They Sing (`HeadlessPlaytestSession`) concurrent wave runner.
 *
 * Reads a wave plan JSON and drives N concurrent 7-ASI-faction matches where
 * every playable faction is controlled via native `{ type: 'webhook' }` calls
 * to the Python `run_workflow` Helium/Neon subagent bridge.
 *
 * Validates every raw `theysing.traceEvent.v1` log on completion and writes
 * clean per-episode JSON summaries + raw engine JSONL logs.
 */

import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const THEYSING_ROOT = '<LOCAL_PATH>/theysing-1b-dataset/TheySing';
const { createDefaultConfig, normalizeIncomingConfig } = require(`${THEYSING_ROOT}/dist-harness/harness/config.js`);
const { HeadlessPlaytestSession } = require(`${THEYSING_ROOT}/dist-harness/harness/HeadlessPlaytestSession.js`);
const { PLAYABLE_FACTIONS } = require(`${THEYSING_ROOT}/dist-harness/harness/serialize.js`);
const { validateTraceEvent } = require(`${THEYSING_ROOT}/dist-harness/harness/trace.js`);

function parseArgs(argv) {
  const out = {
    plan: '',
    webhookUrl: '',
    outDir: '',
    concurrency: 4,
    timeoutMs: 3600000,
  };
  for (let i = 2; i < argv.length; i += 1) {
    const k = argv[i];
    const v = argv[i + 1];
    if (k === '--plan') { out.plan = v; i += 1; }
    else if (k === '--webhook-url') { out.webhookUrl = v; i += 1; }
    else if (k === '--out-dir') { out.outDir = v; i += 1; }
    else if (k === '--concurrency') { out.concurrency = Math.max(1, Number(v) || 1); i += 1; }
    else if (k === '--timeout-ms') { out.timeoutMs = Math.max(60000, Number(v) || 3600000); i += 1; }
  }
  if (!out.plan || !out.webhookUrl || !out.outDir) {
    throw new Error('Required: --plan <json> --webhook-url <url> --out-dir <dir>');
  }
  return out;
}

function validateEngineLog(logPath) {
  if (!fs.existsSync(logPath)) {
    return { checked_entries: 0, errors: 1, warnings: 0, missing: true };
  }
  const lines = fs.readFileSync(logPath, 'utf8').split(/\r?\n/).filter((l) => l.trim());
  let checked = 0;
  let errors = 0;
  let warnings = 0;
  for (let i = 0; i < lines.length; i += 1) {
    let entry;
    try {
      entry = JSON.parse(lines[i]);
    } catch {
      errors += 1;
      continue;
    }
    if (!entry.trace) {
      errors += 1;
      continue;
    }
    checked += 1;
    const issues = validateTraceEvent(entry.trace, i);
    for (const iss of issues) {
      if (iss.severity === 'error') errors += 1;
      else warnings += 1;
    }
  }
  return { checked_entries: checked, errors, warnings, line_count: lines.length };
}

function computeFactionScore(snap, fid) {
  const f = snap.state?.factions?.[fid];
  const ctrl = snap.state?.control?.[fid] || { nodes: 0, units: 0 };
  if (!f) return 0;
  const tl = f.techLevel || {};
  const techSum = (tl.KINETIC || 0) + (tl.INFO || 0) + (tl.LOGIC || 0) + (tl.MEMETIC || 0);
  return Number(
    (
      ctrl.nodes * 18 +
      ctrl.units * 6 +
      techSum * 5 +
      (f.flops || 0) * 0.15 +
      (f.influence || 0) * 0.15 +
      (f.powerBands?.length || 0) * 10 +
      (f.artifacts?.length || 0) * 12
    ).toFixed(2)
  );
}

async function runMatch(matchSpec, cfg) {
  const engineLogsDir = path.join(cfg.outDir, 'engine_logs');
  const episodesDir = path.join(cfg.outDir, 'episodes');
  fs.mkdirSync(engineLogsDir, { recursive: true });
  fs.mkdirSync(episodesDir, { recursive: true });

  const matchId = matchSpec.match_id;
  const epPath = path.join(episodesDir, `${matchId}.json`);
  if (fs.existsSync(epPath)) {
    console.log(JSON.stringify({ event: 'match_skipped_existing', match_id: matchId }));
    return JSON.parse(fs.readFileSync(epPath, 'utf8'));
  }

  const base = createDefaultConfig();
  const rawCfg = {
    name: matchId,
    maxTurns: matchSpec.max_turns,
    seed: matchSpec.seed,
    enforcementMode: matchSpec.enforcement_mode || 'graduated',
    autoAdvanceNegotiation: true,
    logDir: engineLogsDir,
    factionLabels: base.factionLabels,
    agents: {},
  };

  if (matchSpec.scenario_file) {
    rawCfg.scenarioPath = path.join(THEYSING_ROOT, 'playtest', 'scenarios', matchSpec.scenario_file);
  }

  for (const fid of PLAYABLE_FACTIONS) {
    rawCfg.agents[fid] = {
      type: 'webhook',
      url: cfg.webhookUrl,
      timeoutMs: cfg.timeoutMs,
    };
  }

  const sessionCfg = await normalizeIncomingConfig(rawCfg, THEYSING_ROOT);
  const t0 = Date.now();
  const session = new HeadlessPlaytestSession(sessionCfg, matchId);
  await session.initialize();

  console.log(JSON.stringify({
    event: 'match_started',
    match_id: matchId,
    seed: matchSpec.seed,
    scenario: matchSpec.scenario_file || 'default_open_7asi',
    max_turns: matchSpec.max_turns,
    enforcement_mode: sessionCfg.enforcementMode,
  }));

  const finalSnap = await session.runToCompletion();
  const wallSec = Number(((Date.now() - t0) / 1000).toFixed(2));
  const engineLogPath = path.join(engineLogsDir, `${matchId}.jsonl`);
  const traceVal = validateEngineLog(engineLogPath);

  const standings = PLAYABLE_FACTIONS.map((fid) => {
    const f = finalSnap.state?.factions?.[fid] || {};
    const c = finalSnap.state?.control?.[fid] || { nodes: 0, units: 0 };
    const tl = f.techLevel || {};
    const techSum = (tl.KINETIC || 0) + (tl.INFO || 0) + (tl.LOGIC || 0) + (tl.MEMETIC || 0);
    return {
      faction_id: fid,
      model_tier: matchSpec.seats?.[fid]?.model_tier || 'unknown',
      model_family: matchSpec.seats?.[fid]?.model_family || 'unknown',
      reasoning_level: matchSpec.seats?.[fid]?.reasoning_level || 'unknown',
      score: computeFactionScore(finalSnap, fid),
      nodes: c.nodes || 0,
      units: c.units || 0,
      flops: Number((f.flops || 0).toFixed(2)),
      influence: Number((f.influence || 0).toFixed(2)),
      tech_total: techSum,
      unlocked_doctrines: f.unlockedDoctrines || [],
      memetic_alignment: f.memeticAlignment || null,
    };
  }).sort((a, b) => b.score - a.score || b.nodes - a.nodes || b.units - a.units);

  standings.forEach((row, idx) => { row.rank = idx + 1; });

  const summary = {
    schema: 'theysing.episode.v1',
    wave_id: matchSpec.wave_id,
    match_id: matchId,
    match_type: matchSpec.match_type,
    pair_group: matchSpec.pair_group || null,
    seed: matchSpec.seed,
    scenario_file: matchSpec.scenario_file || 'default_open_7asi',
    scenario_name: finalSnap.scenario?.name || 'DEFAULT_OPEN_7ASI',
    enforcement_mode: finalSnap.enforcementMode,
    max_turns: matchSpec.max_turns,
    turns_played: finalSnap.turn,
    status: finalSnap.status,
    winner: finalSnap.winner || null,
    leader: standings[0]?.faction_id || null,
    completion_reason: finalSnap.completionReason || null,
    counters: finalSnap.state?.counters || {},
    active_pacts_end: (finalSnap.activePacts || []).length,
    active_pacts: finalSnap.activePacts || [],
    messages_total_tail: (finalSnap.recentMessages || []).length,
    lexicons_count: (finalSnap.lexicons || []).length,
    decode_receipts_count: (finalSnap.decodeReceipts || []).length,
    institution_actions_count: (finalSnap.institutionActions || []).length,
    standings,
    seats: matchSpec.seats,
    trace_validation: traceVal,
    wall_time_s: wallSec,
    finished_at_utc: new Date().toISOString(),
  };

  fs.writeFileSync(epPath, JSON.stringify(summary, null, 2) + '\n', 'utf8');
  console.log(JSON.stringify({
    event: 'match_completed',
    match_id: matchId,
    turns: finalSnap.turn,
    winner: summary.winner,
    leader: summary.leader,
    trace_errors: traceVal.errors,
    wall_time_s: wallSec,
  }));
  return summary;
}

async function main() {
  const cfg = parseArgs(process.argv);
  const plan = JSON.parse(fs.readFileSync(cfg.plan, 'utf8'));
  const matches = plan.matches || [];
  let cursor = 0;
  const results = [];
  const errors = [];

  async function worker() {
    while (cursor < matches.length) {
      const idx = cursor;
      cursor += 1;
      const spec = matches[idx];
      try {
        const res = await runMatch(spec, cfg);
        results.push(res);
      } catch (err) {
        const msg = err instanceof Error ? err.stack || err.message : String(err);
        errors.push({ match_id: spec.match_id, error: msg });
        console.error(JSON.stringify({ event: 'match_error', match_id: spec.match_id, error: msg }));
      }
    }
  }

  const workers = Array.from({ length: Math.min(cfg.concurrency, Math.max(1, matches.length)) }, () => worker());
  await Promise.all(workers);

  const manifestOut = {
    wave_id: plan.wave_id,
    completed: results.length,
    failed: errors.length,
    errors,
    finished_at_utc: new Date().toISOString(),
  };
  fs.writeFileSync(path.join(cfg.outDir, 'runner_summary.json'), JSON.stringify(manifestOut, null, 2) + '\n', 'utf8');
  console.log(JSON.stringify({ event: 'wave_runner_done', ...manifestOut }));
  if (errors.length > 0 && results.length === 0) {
    process.exit(1);
  }
}

main().catch((err) => {
  console.error(err && err.stack ? err.stack : String(err));
  process.exit(1);
});
