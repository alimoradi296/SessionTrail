"""Synthetic multi-home discovery. No real agent homes or transcripts."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

from agent_sessions.cli import cmd_bulk, export_session
from agent_sessions.analysis.search import search_archive
from agent_sessions.analysis.doctor import Doctor
from agent_sessions.parsers.codex import CodexParser
from agent_sessions.renderers.json_index import JsonIndexRenderer
from agent_sessions.renderers.markdown import MarkdownRenderer
from agent_sessions.sources import codex_homes, codex_sessions_root

SID = '11111111-1111-4111-8111-111111111111'
OTHER = '22222222-2222-4222-8222-222222222222'
THIRD = '33333333-3333-4333-8333-333333333333'


def rollout(sid, text, *, tokens=None, compacted=None):
    rows = [
        {'type': 'session_meta', 'timestamp': '2026-02-03T10:00:00Z',
         'payload': {'id': sid, 'cwd': '/workspace/example-project'}},
        {'type': 'response_item', 'timestamp': '2026-02-03T10:00:01Z',
         'payload': {'type': 'message', 'role': 'user',
                     'content': [{'type': 'input_text', 'text': text}]}},
    ]
    if tokens:
        rows.append({'type': 'event_msg', 'timestamp': '2026-02-03T10:00:02Z',
                     'payload': {'type': 'token_count', 'info': {'total_token_usage': tokens}}})
    if compacted:
        for index, window in enumerate(compacted, start=3):
            rows.append({'type': 'compacted', 'timestamp': f'2026-02-03T10:00:0{index}Z',
                         'payload': {'window_id': window}})
    return rows


class SourceHomeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        home_patch = patch.object(Path, 'home', return_value=self.home)
        home_patch.start()
        self.addCleanup(home_patch.stop)
        self.config = self.home / 'source-config.json'
        env_patch = patch.dict(os.environ, {'AGENT_SESSIONS_CONFIG': str(self.config)})
        env_patch.start()
        self.addCleanup(env_patch.stop)

    def write(self, path, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('\n'.join(json.dumps(row) for row in rows) + '\n', encoding='utf-8')
        return path

    def write_config(self, homes):
        self.config.write_text(json.dumps({'codex_homes': homes}), encoding='utf-8')

    def test_default_home_ignores_unlisted_sibling(self):
        default = self.write(
            self.home / '.codex/sessions/2026/02/03/default.jsonl',
            rollout(SID, 'Default home request.'),
        )
        self.write(
            self.home / '.codex-alt/sessions/2026/02/03/alt.jsonl',
            rollout(OTHER, 'Unlisted home request.'),
        )
        self.assertEqual([home.profile for home in codex_homes()], ['default'])
        self.assertEqual(CodexParser.list_sessions(), [default])

    def test_configured_homes_are_listed_with_profiles_and_titles(self):
        first = self.home / 'homes/work'
        second = self.home / 'homes/personal'
        first_path = self.write(first / 'sessions/2026/02/03/work.jsonl',
                                rollout(SID, 'Work home request.', tokens={'input_tokens': 10, 'output_tokens': 4}))
        second_path = self.write(second / 'sessions/2026/02/03/personal.jsonl',
                                 rollout(OTHER, 'Personal home request.'))
        (first / 'session_index.jsonl').write_text(
            json.dumps({'id': SID, 'thread_name': 'Work title'}) + '\n', encoding='utf-8')
        (second / 'session_index.jsonl').write_text(
            json.dumps({'id': OTHER, 'thread_name': 'Personal title'}) + '\n', encoding='utf-8')
        self.write_config([
            {'path': str(first), 'profile': 'work'},
            {'path': str(second), 'profile': 'personal'},
        ])
        self.assertEqual(sorted(CodexParser.list_sessions()), sorted([first_path, second_path]))
        work = CodexParser.parse(first_path)
        personal = CodexParser.parse(second_path)
        self.assertEqual(work.profile, 'work')
        self.assertEqual(work.title, 'Work title')
        self.assertEqual(work.token_basis, 'last_snapshot')
        self.assertEqual(work.usage.output_tokens, 4)
        self.assertEqual(personal.profile, 'personal')
        self.assertEqual(personal.title, 'Personal title')
        self.assertEqual(personal.token_basis, 'unavailable')
        self.assertIn('**Token basis:** last_snapshot', MarkdownRenderer.render(work))
        self.assertIn('**Token basis:** unavailable', MarkdownRenderer.render(personal))
        row = JsonIndexRenderer.session_to_dict(work)
        self.assertEqual(row['profile'], 'work')
        self.assertEqual(row['token_basis'], 'last_snapshot')
        self.assertIsNone(row['compactions'])

    def test_compaction_windows_are_unique(self):
        path = self.write(
            self.home / '.codex/sessions/2026/02/03/compact.jsonl',
            rollout(SID, 'Compacted request.', compacted=['win-a', 'win-a', 'win-b']),
        )
        session = CodexParser.parse(path)
        self.assertEqual(session.compactions, 2)
        self.assertIn('**Compactions:** 2 (source-recorded)', MarkdownRenderer.render(session))

    def test_hook_root_requires_configured_home(self):
        listed = self.home / 'homes/listed'
        unlisted = self.write(
            self.home / 'homes/other/sessions/2026/02/03/other.jsonl',
            rollout(SID, 'Other home request.'),
        )
        listed_path = self.write(
            listed / 'sessions/2026/02/03/listed.jsonl',
            rollout(OTHER, 'Listed home request.'),
        )
        self.write_config([{'path': str(listed), 'profile': 'listed'}])
        self.assertEqual(codex_sessions_root(listed_path), (listed / 'sessions').resolve())
        self.assertIsNone(codex_sessions_root(unlisted))

    def test_same_session_id_in_two_profiles_is_archived_separately(self):
        first = self.home / 'homes/one'
        second = self.home / 'homes/two'
        self.write(first / 'sessions/a.jsonl', rollout(THIRD, 'First copy.'))
        self.write(second / 'sessions/b.jsonl', rollout(THIRD, 'Second copy.'))
        (first / 'session_index.jsonl').write_text(json.dumps({'id': THIRD, 'thread_name': 'First title'}) + '\n')
        (second / 'session_index.jsonl').write_text(json.dumps({'id': THIRD, 'thread_name': 'Second title'}) + '\n')
        self.write_config([
            {'path': str(first), 'profile': 'one'},
            {'path': str(second), 'profile': 'two'},
        ])
        with self.assertRaisesRegex(ValueError, 'select a profile'):
            CodexParser.find_session_files(THIRD)
        self.assertEqual(len(CodexParser.find_session_files(THIRD, profile='two')), 1)
        out = self.home / 'exports-duplicates'
        args = Namespace(agent='codex', project=None, output=str(out), cwd=None,
                         dry_run=False, coverage=False, since=None, until=None)
        with contextlib.redirect_stdout(io.StringIO()):
            cmd_bulk(args)
        payload = json.loads((out / 'sessions.json').read_text())
        rows = [row for row in payload['sessions'] if row['id'] == THIRD]
        self.assertEqual(payload['version'], 2)
        self.assertEqual({row['profile'] for row in rows}, {'one', 'two'})
        self.assertEqual({row['title'] for row in rows}, {'First title', 'Second title'})
        self.assertEqual(len({row['file'] for row in rows}), 2)
        self.assertTrue(all((out / row['file']).is_file() for row in rows))
        self.assertTrue(all(f"**Profile:** {row['profile']}" in (out / row['file']).read_text() for row in rows))
        self.assertEqual((out / 'SESSION_INDEX.md').read_text().count(f'[{THIRD}'), 2)
        hits = search_archive(out, 'copy', match='any')['hits']
        self.assertEqual({hit['profile'] for hit in hits}, {'one', 'two'})
        self.assertEqual(Doctor(out, agents=['codex']).run()['exit_code'], 0)

    def test_bulk_exports_each_configured_home(self):
        first = self.home / 'homes/work'
        second = self.home / 'homes/personal'
        self.write(first / 'sessions/work.jsonl', rollout(SID, 'Work home request.'))
        self.write(second / 'sessions/personal.jsonl', rollout(OTHER, 'Personal home request.'))
        self.write_config([
            {'path': str(first), 'profile': 'work'},
            {'path': str(second), 'profile': 'personal'},
        ])
        out = self.home / 'exports'
        args = Namespace(agent='codex', project=None, output=str(out), cwd=None,
                         dry_run=False, coverage=False, since=None, until=None)
        with contextlib.redirect_stdout(io.StringIO()):
            cmd_bulk(args)
        rows = json.loads((out / 'sessions.json').read_text())['sessions']
        self.assertEqual(sorted(row['profile'] for row in rows), ['personal', 'work'])
        self.assertEqual(len(rows), 2)

    def test_export_keeps_profile_on_the_index(self):
        path = self.write(
            self.home / '.codex/sessions/2026/02/03/default.jsonl',
            rollout(SID, 'Default home request.', tokens={'output_tokens': 7, 'input_tokens': 3}),
        )
        out = self.home / 'exports'
        export_session(CodexParser.parse(path), out)
        row = json.loads((out / 'sessions.json').read_text())['sessions'][0]
        self.assertEqual(row['profile'], 'default')
        self.assertEqual(row['token_basis'], 'last_snapshot')
        self.assertEqual(row['tokens']['output'], 7)
        text = (out / row['file']).read_text()
        self.assertIn('**Token basis:** last_snapshot', text)
        self.assertNotIn('**Compactions:**', text)


if __name__ == '__main__':
    unittest.main()
