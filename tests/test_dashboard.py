"""Local dashboard reads archive fields only."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from agent_sessions.analysis.dashboard import build_dashboard, load_sessions, write_dashboard
from agent_sessions.cli import cmd_dashboard
from argparse import Namespace


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.archive = Path(self.tmp.name) / 'archive'
        self.archive.mkdir()
        self.sessions = [
            {
                'id': 'a', 'agent': 'codex', 'profile': 'work', 'project_slug': 'example-project',
                'date': '2026-02-03', 'message_count': 4, 'title': 'Recorded <session>',
                'token_basis': 'last_snapshot',
                'tokens': {'output': 12, 'total': 40},
                'compactions': 2,
            },
            {
                'id': 'b', 'agent': 'cursor', 'profile': '', 'cwd': '/workspace/example-project',
                'date': '2026-02-04', 'date_source': 'file_mtime', 'message_count': 2,
                'title': 'No usage',
                'token_basis': 'unavailable',
                'tokens': {'output': 0, 'total': 0},
            },
            {
                'id': 'c', 'agent': 'codex', 'profile': 'work', 'project_slug': 'example-project',
                'date': '2026-02-10', 'message_count': 1, 'title': 'Later session',
                'token_basis': 'last_snapshot',
                'tokens': {'output': 5, 'total': 9},
                'compactions': 0,
            },
        ]
        (self.archive / 'sessions.json').write_text(json.dumps({
            'version': 1, 'count': len(self.sessions), 'sessions': self.sessions,
        }))

    def test_until_is_exclusive_and_missing_tokens_stay_unavailable(self):
        rows = load_sessions(self.archive, since='2026-02-03', until='2026-02-10')
        self.assertEqual([row['id'] for row in rows], ['a', 'b'])
        summary = build_dashboard(rows)
        self.assertEqual(summary['sessions'], 2)
        self.assertEqual(summary['output_tokens'], 12)
        self.assertEqual(summary['sessions_without_tokens'], 1)
        self.assertEqual(summary['estimated_dates'], 1)
        self.assertEqual(summary['compactions'], 2)
        cursor = summary['agents']['cursor']
        self.assertEqual(cursor['without_tokens'], 1)
        self.assertEqual(cursor['with_tokens'], 0)
        missing = next(row for row in summary['rows'] if row['agent'] == 'cursor')
        self.assertIsNone(missing['output'])
        self.assertIsNone(missing['compactions'])

    def test_html_escapes_titles_and_marks_missing_usage(self):
        output = Path(self.tmp.name) / 'dashboard'
        html_path = write_dashboard(self.archive, output, since='2026-02-03', until='2026-02-10')
        html = html_path.read_text(encoding='utf-8')
        self.assertIn('Recorded &lt;session&gt;', html)
        self.assertNotIn('Recorded <session>', html)
        self.assertIn('—', html)
        self.assertIn('Keep it outside Git', html)
        payload = json.loads((output / 'dashboard.json').read_text())
        self.assertEqual(payload['output_tokens'], 12)
        self.assertNotIn('verdict', html.lower())

    def test_cli_writes_private_dashboard(self):
        output = Path(self.tmp.name) / 'out'
        cmd_dashboard(Namespace(
            directory=str(self.archive), output=str(output),
            since='2026-02-01', until='2026-03-01',
        ))
        self.assertTrue((output / 'dashboard.html').is_file())

    @unittest.skipUnless(os.name == 'posix', 'POSIX file modes')
    def test_dashboard_outputs_are_owner_only(self):
        output = Path(self.tmp.name) / 'private-dashboard'
        previous = os.umask(0o022)
        self.addCleanup(os.umask, previous)
        write_dashboard(self.archive, output)
        for name in ('dashboard.html', 'dashboard.json'):
            mode = (output / name).stat().st_mode & 0o777
            self.assertEqual(mode, 0o600, name)


if __name__ == '__main__':
    unittest.main()
