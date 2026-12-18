"""Read-only evaluation. Never approves/writes cases. Live calls require --live-openai."""
import argparse
import asyncio
import json
import math
import platform
import statistics
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from agent import Agent
from config import Settings
from llm import BriefingService, PROMPT_VERSION, template_briefing
from mcp_client import MCPError


async def evaluate(live):
    settings = Settings.from_env()
    if live and settings.mode != 'openai':
        raise SystemExit('Configure LLM_MODE=openai, chave e modelo antes da avaliação online.')
    if not live:
        settings = replace(settings, mode='offline')
    llm = BriefingService(settings)
    agent = Agent(settings, llm)
    results = []
    try:
        for case in json.loads((Path(__file__).parent / 'evaluation/cases.json').read_text()):
            start = time.monotonic()
            row = {'id': case['id']}
            try:
                p = await agent.prepare(case['client'], case['transaction'], case['reason'], 'evaluation-session-'+'0'*32)
                row.update(passed=not case.get('error', False) and p['context']['eligibility']['eligible']==case.get('eligible') and p['case'] is None,
                    eligible=p['context']['eligibility']['eligible'], source=p['briefing']['source'],
                    metrics=p['briefing']['metrics'], briefing=p['briefing']['content'],
                    template=template_briefing(p['context']).content,
                    human_review='pending' if live else 'not_applicable')
                if live and row['source'] != 'openai': row['passed'] = False
            except (MCPError, ValueError) as exc:
                row.update(passed=bool(case.get('error')), error_type=type(exc).__name__)
            row['latency_ms'] = round((time.monotonic()-start)*1000, 2)
            results.append(row)
    finally:
        await llm.close()
    latencies = sorted(row['latency_ms'] for row in results if 'source' in row)
    report = {'timestamp': datetime.now(timezone.utc).isoformat(), 'mode': settings.mode,
        'model': settings.model if live else None, 'prompt_version': PROMPT_VERSION,
        'environment': platform.platform(), 'count': len(results),
        'passed': sum(row['passed'] for row in results),
        'latency_sample_size': len(latencies),
        'median_ms': statistics.median(latencies) if latencies else None,
        'p95_ms': latencies[math.ceil(.95*len(latencies))-1] if latencies else None,
        'limitation': 'Small local sample; automated checks do not establish semantic safety or human usefulness.',
        'results': results}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return all(row['passed'] for row in results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--live-openai', action='store_true', help='Makes billable OpenAI calls using configured key')
    args = parser.parse_args()
    raise SystemExit(0 if asyncio.run(evaluate(args.live_openai)) else 1)
