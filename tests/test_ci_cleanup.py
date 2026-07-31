import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / '.github' / 'workflows' / 'ci.yaml'


class TestCICleanup(unittest.TestCase):
    def test_no_global_docker_stop(self):
        text = WORKFLOW.read_text()
        self.assertNotIn(
            'docker stop $(docker ps -aq)',
            text,
            'Stopping all containers via docker ps -aq can kill unrelated jobs',
        )


