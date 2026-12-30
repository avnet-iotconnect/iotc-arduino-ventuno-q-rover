# SPDX-License-Identifier: MIT
# Copyright (C) 2026 Avnet
"""The rover app's command parsing and delivery filter, which run on a PC without the board."""
from pathlib import Path
import json
import re
import sys
import unittest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'app' / 'python'))

from command_delivery import DeliveryFilter  # noqa: E402
from rover_commands import CommandError, Rover  # noqa: E402

NOW = 1_800_000_000.0


def tag(command_id, sent_at=NOW):
    return '#%s@%d' % (command_id, sent_at * 1000)


class DeliveryFilterTest(unittest.TestCase):
    def setUp(self):
        self.filter = DeliveryFilter()

    def test_untagged_commands_always_run(self):
        self.assertEqual(self.filter.check(['50', '1000'], NOW), (['50', '1000'], None))
        self.assertEqual(self.filter.check(None, NOW), ([], None))

    def test_only_the_first_copy_runs(self):
        self.assertEqual(self.filter.check(['50', tag('aaaaaa')], NOW + 1), (['50'], None))
        self.assertEqual(self.filter.check(['50', tag('aaaaaa', NOW + 3)], NOW + 4)[1], 'ok: already received')

    def test_late_copy_is_dropped_and_its_resend_runs(self):
        self.assertIn('expired', self.filter.check(['50', tag('aaaaaa')], NOW + 8)[1])
        self.assertIsNone(self.filter.check(['50', tag('aaaaaa', NOW + 8)], NOW + 9)[1])

    def test_move_overtaken_by_a_stop_is_dropped(self):
        self.assertIsNone(self.filter.check([tag('stop01', NOW + 1)], NOW + 1.5)[1])
        self.assertIn('newer command', self.filter.check(['50', tag('move01')], NOW + 2)[1])

    def test_wrong_board_clock_does_not_block_commands(self):
        self.assertIsNone(self.filter.check([tag('aaaaaa')], NOW + 10 * 365 * 86400)[1])
        self.assertIsNone(self.filter.check([tag('bbbbbb')], 0)[1])


class RoverTest(unittest.TestCase):
    def setUp(self):
        self.drives = []
        self.rover = Rover(lambda wheels, ms: self.drives.append((wheels, ms)), lambda: self.drives.append('stop'),
                           lambda: 'shield ok')

    def test_every_dashboard_command_is_accepted(self):
        page = (REPO / 'dashboard' / 'dashboard.html').read_text()
        for name in re.findall(r'data-travel="([\w-]+)"', page):
            self.rover.handle(name, ['50', '1000'])
        for name, args in re.findall(r'data-cmd="([\w-]+)"(?: data-arg="([^"]*)")?', page):
            self.rover.handle(name, args.split())
        self.rover.handle('move', ['-25', '25', '100'])
        self.rover.handle('drive', ['40', '0', '20', '1000'])
        self.rover.handle('trim', ['95', '100', '95', '100'])
        self.assertIn(([30, 0, 0, 0], 2000), self.drives)
        self.assertIn(([50, -50, -50, 50], 1000), self.drives)
        self.assertEqual(self.rover.trim, [95, 100, 95, 100])

    def test_bad_values_are_refused(self):
        for name, args in (('forward', ['101']), ('forward', ['50', '10001']), ('wheels', ['1', '2']), ('dance', [])):
            with self.assertRaises(CommandError):
                self.rover.handle(name, args)


class TemplateTest(unittest.TestCase):
    def test_template_covers_the_telemetry(self):
        template = json.loads((REPO / 'templates' / 'ventuno-rover-template.json').read_text())
        sender = (REPO / 'app' / 'python' / 'main.py').read_text().split('def send_telemetry')[1].split('})')[0]
        self.assertEqual({a['name'] for a in template['attributes']}, set(re.findall(r'^        "(\w+)":', sender, re.M)))


if __name__ == '__main__':
    unittest.main()
