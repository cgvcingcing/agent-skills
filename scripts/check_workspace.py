#!/usr/bin/env python3
"""Run package tests and exercise every declared installation in isolated roots."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def invoke(arguments, cwd=ROOT):
    completed = subprocess.run(arguments, cwd=cwd, capture_output=True, text=True, timeout=180)
    if completed.returncode:
        raise RuntimeError('Command failed: ' + ' '.join(str(item) for item in arguments) +
                           '\n' + completed.stdout + completed.stderr)
    return completed


def manager_config():
    return json.loads((ROOT / 'skills.json').read_text(encoding='utf-8'))['skills']


def check_installations():
    with tempfile.TemporaryDirectory(prefix='agent-skills-check-') as directory:
        scratch = Path(directory)
        roots = {name: scratch / name for name in ['codex', 'claude', 'zcode', 'dsh', 'antigravity']}
        options = ['--state-dir', str(scratch / 'state')]
        for platform, path in roots.items():
            options.extend([f'--{platform}-root', str(path)])
        manager = [sys.executable, str(ROOT / 'manage.py')]
        result = json.loads(invoke([*manager, 'sync', *options, '--json']).stdout)
        checked = json.loads(invoke([*manager, 'check', *options, '--json']).stdout)
        if not checked['ok']:
            raise ValueError('Installed resources do not match their source packages')
        repeat = json.loads(invoke([*manager, 'sync', *options, '--dry-run', '--json']).stdout)
        if repeat['operations']:
            raise ValueError('A repeated installation would unexpectedly change resources')
        helpers = [
            ('doc-to-html', 'scripts/md2html.py'),
            ('interaction-flow', 'scripts/render_flow.py'),
            ('spec2testplan', 'scripts/spec2testplan.py'),
            ('extract-test-points', 'scripts/testpoint_formatter.py'),
            ('extract-test-points', 'scripts/diagram_generator.py'),
            ('test-handoff', 'scripts/render_form.py'),
        ]
        for name, relative in helpers:
            invoke([sys.executable, str(roots['codex'] / 'skills' / name / relative), '--help'])
        points = scratch / 'points.json'
        points.write_text(json.dumps({
            'metadata': {'requirement_name': 'Synthetic smoke', 'sources': ['spec.md'], 'schema_version': 2},
            'requirements': [{'id': 'REQ-001', 'summary': 'Smoke rule', 'source_ref': 'spec.md §1', 'status': 'clear'}],
            'test_points': [{
                'id': 'TP-001', 'module': 'Smoke', 'feature': 'Check', 'title': 'Installed formatter check',
                'priority': 'P1', 'priority_reason': 'Ensures installed formatter runs offline.',
                'scenario': '正向', 'basis': 'explicit', 'requirement_ids': ['REQ-001'],
                'source_ref': 'spec.md §1', 'check_point': 'Run installed formatter on valid JSON.',
                'expected': 'Produces Markdown containing TP-001 and REQ-001.',
                'status': 'ready', 'question_ids': [], 'methods': ['场景法'],
            }],
        }, ensure_ascii=False), encoding='utf-8')
        report_md = scratch / 'points.md'
        invoke([sys.executable, str(roots['codex'] / 'skills/extract-test-points/scripts/testpoint_formatter.py'),
                '--input', str(points), '--output', str(report_md)])
        rendered_text = report_md.read_text(encoding='utf-8')
        if 'TP-001' not in rendered_text or 'REQ-001' not in rendered_text:
            raise ValueError('Generated test-points report is missing traceability')
        warmed = {name: skill for name, skill in manager_config().items() if skill.get('warmup')}
        for name, skill in warmed.items():
            cache = roots['codex'] / 'skills' / name / skill['runtime_cache']
            if not cache.is_dir() or not any(cache.iterdir()):
                raise ValueError(f'Runtime cache was not warmed during installation: {cache}')
        return {'installations': len(checked['installations']), 'helpers': len(helpers),
                'idempotent': True, 'testpoints_rendered': True, 'warmed': len(warmed),
                'backup_created': bool(result['backup_id'])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    suites = [
        ('manager', ROOT),
        ('doc-to-html', ROOT / 'doc2html-skill'),
        ('interaction-flow', ROOT / 'interaction-flow'),
        ('spec2testplan', ROOT / 'spec2testplan-skill'),
        ('extract-test-points', ROOT / 'test-analysis-framework'),
        ('test-handoff', ROOT / 'test-handoff'),
    ]
    report = {'checked_at': datetime.now(timezone.utc).isoformat(), 'suites': []}
    try:
        for name, directory in suites:
            print('Checking ' + name + '...', flush=True)
            completed = invoke([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v'], cwd=directory)
            output = completed.stdout + completed.stderr
            count = re.search(r'Ran (\d+) tests?', output)
            if count is None:
                raise ValueError('No test summary was produced by ' + name)
            report['suites'].append({'name': name, 'tests': int(count.group(1)), 'passed': True})
            print('  ' + count.group(1) + ' tests passed.', flush=True)
        print('Checking isolated platform installations...', flush=True)
        report['integration'] = check_installations()
        report['tests_passed'] = sum(item['tests'] for item in report['suites'])
        report['ok'] = True
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
