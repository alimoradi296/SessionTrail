"""Stats command aggregation and Codex usage semantics."""

import contextlib
import io
import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

from agent_sessions.cli import cmd_stats


class StatsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name)

    def write_index(self, sessions):
        payload = dict(version=1, count=len(sessions), sessions=sessions)
        (self.out / 'sessions.json').write_text(json.dumps(payload))

    def test_codex_footer_documents_cumulative_snapshots(self):
        self.write_index([
            dict(
                id='11111111-1111-4111-8111-111111111111',
                agent='codex',
                message_count=2,
                duration_seconds=3600,
                token_basis='last_snapshot',
                tokens=dict(input=100, output=50, cache_read=80, total=150),
            ),
        ])
        with contextlib.redirect_stdout(io.StringIO()) as output:
            cmd_stats(Namespace(directory=str(self.out)))
        text = output.getvalue()
        self.assertIn('Output tokens:  50', text)
        self.assertIn('Total tokens:   150', text)
        self.assertIn('No token record: 0', text)
        self.assertIn('cache_read', text)
        self.assertIn('total_token_usage', text)

    def test_missing_tokens_are_unavailable_not_zero_spend(self):
        self.write_index([
            dict(id='a', agent='codex', message_count=1, token_basis='last_snapshot',
                 tokens=dict(output=40, total=100)),
            dict(id='b', agent='cursor', message_count=1, token_basis='unavailable',
                 tokens=dict(total=0)),
        ])
        with contextlib.redirect_stdout(io.StringIO()) as output:
            cmd_stats(Namespace(directory=str(self.out)))
        text = output.getvalue()
        self.assertIn('Total sessions: 2', text)
        self.assertIn('Output tokens:  40', text)
        self.assertIn('Total tokens:   100', text)
        self.assertIn('No token record: 1', text)
        self.assertIn('cursor: 1 sessions, tokens unavailable', text)
        self.assertNotIn('cursor: 1 sessions, 0 tokens', text)


if __name__ == '__main__':
    unittest.main()
