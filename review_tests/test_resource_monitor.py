import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import resource_monitor as monitor


GIB = 1024 ** 3


class ResourceFixtures(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.proc = self.root / 'proc'
        self.cgroup = self.root / 'cgroup'
        self.drm = self.root / 'drm'

    def write(self, path, text):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding='ascii')

    def collect(self, **options):
        return monitor.snapshot(self.root, proc=self.proc, cgroups=self.cgroup,
                                drm=self.drm, interval=0, **options)

    def host(self, gib):
        self.write('proc/self/cgroup', '0::/system.slice/audit.scope\n')
        self.write('proc/meminfo', f'MemTotal: {gib * 1024 ** 2} kB\n'
                   f'MemAvailable: {(gib - 4) * 1024 ** 2} kB\n'
                   'SwapTotal: 1048576 kB\nSwapFree: 524288 kB\n')
        for group in ('system.slice', 'system.slice/audit.scope'):
            self.write(f'cgroup/{group}/memory.max', 'max')
            self.write(f'cgroup/{group}/cpu.max', 'max 100000')

    def test_capacity_detects_both_host_profiles(self):
        for gib in (32, 64):
            with self.subTest(gib=gib):
                self.host(gib)
                result = self.collect(port=None)
                self.assertEqual(result['schema_version'], 1)
                self.assertEqual(result['memory']['effective_total_bytes'], gib * GIB)
                self.assertEqual(result['memory']['effective_headroom_bytes'], (gib - 4) * GIB)
                self.assertIsNone(result['ollama']['reading'])
                self.assertIsNone(result['gpu']['devices'])

    def test_ancestor_usage_and_child_limit_both_constrain_headroom(self):
        self.host(64)
        for group, limit, used, quota in (
            ('system.slice', 40, 37, 150000),
            ('system.slice/audit.scope', 32, 12, 200000),
        ):
            self.write(f'cgroup/{group}/memory.max', str(limit * GIB))
            self.write(f'cgroup/{group}/memory.current', str(used * GIB))
            self.write(f'cgroup/{group}/cpu.max', f'{quota} 100000')
        result = self.collect(port=None)
        self.assertEqual(result['memory']['effective_total_bytes'], 32 * GIB)
        self.assertEqual(result['memory']['effective_headroom_bytes'], 3 * GIB)
        self.assertEqual(result['cgroup']['reading']['cpu_quota_cores'], 1.5)

    def test_missing_and_malformed_sources_stay_unknown(self):
        self.host(32)
        self.write('cgroup/system.slice/memory.max', 'malformed')
        self.write('proc/pressure/io', 'some avg10=2.50 avg60=4.4 avg300=0.01 total=12000')
        self.write('proc/10/status', 'Name: demo\nVmRSS: 512 kB\n')
        self.write('drm/card0/device/vendor', '0x1002')
        self.write('drm/card0/device/gpu_busy_percent', '0')
        self.write('drm/card0/device/mem_info_vram_used', 'malformed')
        with patch.object(monitor.shutil, 'disk_usage', side_effect=OSError):
            result = self.collect(port=None, pids=(10, 11))
        self.assertIsNone(result['memory']['effective_headroom_bytes'])
        self.assertEqual(result['memory']['host_available_bytes'], 28 * GIB)
        self.assertIsNone(result['disk']['reading'])
        self.assertEqual(result['pressure']['avg10_percent']['io'], {'some': 2.5, 'full': None})
        self.assertEqual(result['gpu']['devices'][0]['busy_percent'], 0)
        self.assertIsNone(result['gpu']['devices'][0]['vram_used_bytes'])
        self.assertEqual(result['processes']['readings'], [
            {'pid': 10, 'rss_bytes': 512 * 1024}, {'pid': 11, 'rss_bytes': None}])

    def test_low_disk_and_swap_pressure_are_reported_as_measured(self):
        self.host(32)
        self.write('proc/meminfo', 'MemAvailable: 4 kB\nSwapTotal: 4096 kB\nSwapFree: 0 kB\n')
        self.write('proc/pressure/memory', 'some avg10=25.50 avg60=1.0 avg300=0.1 total=1100')
        usage = SimpleNamespace(total=GIB, free=4096)
        with patch.object(monitor.shutil, 'disk_usage', return_value=usage):
            result = self.collect(port=None)
        self.assertEqual(result['disk']['reading']['free_bytes'], 4096)
        self.assertEqual(result['memory']['swap_free_bytes'], 0)
        self.assertEqual(result['memory']['effective_headroom_bytes'], 4096)
        self.assertEqual(result['pressure']['avg10_percent']['memory']['some'], 25.5)

    def test_gpu_memory_does_not_increase_effective_ram(self):
        self.host(32)
        self.write('drm/card0/device/vendor', '0x1002')
        self.write('drm/card0/device/mem_info_vram_total', str(2 * GIB))
        self.write('drm/card0/device/mem_info_gtt_total', str(16 * GIB))
        result = self.collect(port=None)
        self.assertEqual(result['gpu']['devices'][0]['gtt_total_bytes'], 16 * GIB)
        self.assertEqual(result['memory']['effective_total_bytes'], 32 * GIB)

    def test_cpu_uses_deltas_and_excludes_io_wait(self):
        self.assertEqual(monitor.cpu_busy((100, 60), (200, 140)), 20.0)
        self.assertIsNone(monitor.cpu_busy((100, 60), (100, 60)))


class OllamaFixtures(unittest.TestCase):
    def test_empty_residency_is_distinct_from_failed_probe(self):
        with patch.object(monitor, 'ollama_get', side_effect=[{'version': '1.2.3'}, {'models': []}]):
            self.assertEqual(monitor.ollama_resources(11434), {'version': '1.2.3', 'resident_models': []})
        with patch.object(monitor.http.client, 'HTTPConnection') as mock:
            mock.return_value.getresponse.side_effect = TimeoutError
            self.assertEqual(monitor.ollama_resources(11434), {'version': None, 'resident_models': None})
            mock.assert_called_with('127.0.0.1', 11434, timeout=0.5)
            self.assertEqual(mock.return_value.request.call_count, 2)

    def test_malformed_and_oversize_responses_are_unavailable(self):
        with patch.object(monitor.http.client, 'HTTPConnection') as mock:
            response = mock.return_value.getresponse.return_value.__enter__.return_value
            response.status = 200
            for body in (b'{invalid', b' ' * (monitor.OLLAMA_RESPONSE_LIMIT + 1), json.dumps([]).encode()):
                response.read.return_value = body
                self.assertIsNone(monitor.ollama_get(11434, '/api/ps'))

    def test_residency_reports_only_selected_metadata(self):
        model = {'name': 'synthetic', 'size': GIB, 'size_vram': 0, 'context_length': 4096,
                 'details': {'irrelevant': 'omitted'}}
        with patch.object(monitor, 'ollama_get', side_effect=[None, {'models': [model]}]):
            self.assertEqual(monitor.ollama_resources(11434)['resident_models'], [
                {'name': 'synthetic', 'size_bytes': GIB, 'vram_bytes': 0, 'context_length': 4096}])
