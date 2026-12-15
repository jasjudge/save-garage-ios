"""Shellix (iPhone and iPad): iOS doesn't let Shellix send or receive broadcasts, so Save Garage never searches there.

- discover() asks only the PS5 the player typed (SAVEGARAGE_PS5_IP) and the one used last, directly: no broadcast route,
  no /24 sweep.
- Pairing on Shellix binds the command port on the wildcard address and announces itself to the PS5 by unicast
  (dt_pair.announce), as a send-back already does (DT_CONSOLE_IP).
- A send-back on Shellix sets DT_CONSOLE_IP as on macOS.
- A probe of one PS5 still works when the socket refuses SO_BROADCAST.
- The save-garage-ios launcher: the PS5 address it accepts, its options, and its port check.
- Control-C stops the service quietly: Shellix's terminal sends it to the launcher and the service both."""
import importlib.machinery
import importlib.util
import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'vendor')]
import app                                          # noqa: E402
from poc import dt_discovery, dt_pair              # noqa: E402

CONSOLE = {'hostId': 'AABBCCDDEEFF', 'host': '192.0.2.10', 'name': 'PS5', 'firmware': '14400005'}


def load_launcher():
    path = ROOT / 'packaging' / 'shellix' / 'save-garage-ios'
    loader = importlib.machinery.SourceFileLoader('save_garage_launcher', str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class Discover(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_no_search_on_shellix(self):
        asked = []

        def probe(host):
            asked.append(host)
            return dict(CONSOLE, host=host) if host == '192.0.2.10' else None
        (self.data / 'last_console.json').write_text(json.dumps({'host': '192.0.2.77'}))
        with patch.object(app, 'SHELLIX', True), patch.object(app, 'PS5_IP', '192.0.2.10'), \
                patch.object(app, 'DATA', self.data), patch.object(app, 'probe_host', probe), \
                patch.object(app, 'run_tool', side_effect=AssertionError('no broadcast on Shellix')), \
                patch.object(app, 'sweep', side_effect=AssertionError('no sweep on Shellix')):
            cons = app.discover()
        self.assertEqual(asked, ['192.0.2.10', '192.0.2.77'])
        self.assertEqual(cons, [CONSOLE])

    def test_a_transfer_process_posing_as_a_ps5_is_left_out(self):
        fake = dict(CONSOLE, hostId='020000000001')
        with patch.object(app, 'SHELLIX', True), patch.object(app, 'PS5_IP', '192.0.2.10'), \
                patch.object(app, 'DATA', self.data), patch.object(app, 'probe_host', lambda h: fake):
            self.assertEqual(app.discover(), [])

    def test_given_ip_is_checked(self):
        for value, want in (('192.168.1.50', '192.168.1.50'), (' 10.0.0.2 ', '10.0.0.2'), ('127.0.0.1', ''),
                            ('0.0.0.0', ''), ('224.0.0.1', ''), ('fe80::1', ''), ('ps5', ''), ('', '')):
            with patch.dict(os.environ, {'SAVEGARAGE_PS5_IP': value}):
                self.assertEqual(app._ps5_ip(), want, value)

    def test_lan_hosts(self):
        """SAVEGARAGE_LAN_HOSTS: the device's own addresses the page may be opened on, IPv4 only."""
        with patch.dict(os.environ, {'SAVEGARAGE_LAN_HOSTS': '192.168.1.23, nope,127.0.0.1,0.0.0.0,fe80::1,10.0.0.5'}):
            self.assertEqual(app._lan_hosts(), ['192.168.1.23', '10.0.0.5'])
        with patch.dict(os.environ, {'SAVEGARAGE_LAN_HOSTS': ''}):
            self.assertEqual(app._lan_hosts(), [])

    def test_shellix_detected_by_env(self):
        with patch.dict(os.environ, {'SAVEGARAGE_SHELLIX': '1'}):
            self.assertTrue(app._shellix())

    def test_select_given_console_at_start(self):
        with patch.object(app, 'PS5_IP', '192.0.2.10'), patch.object(app, 'probe_host', lambda h: dict(CONSOLE)), \
                patch.object(app, '_select_console') as sel, patch.dict(app.STATE, {'console': None}):
            app.select_given_console()
        sel.assert_called_once_with(CONSOLE)

    def test_select_given_console_when_ps5_is_off(self):
        with patch.object(app, 'PS5_IP', '192.0.2.10'), patch.object(app, 'probe_host', lambda h: None), \
                patch.object(app, '_select_console') as sel:
            app.select_given_console()
        sel.assert_not_called()


class ClosedConnection(unittest.TestCase):
    """A browser that hangs up before its answer is written (Safari on iOS switching apps) prints nothing; any other
    error still does."""

    def _error(self, exc):
        srv = app.ThreadingHTTPServer.__new__(app.ThreadingHTTPServer)
        with patch('socketserver.BaseServer.handle_error') as printed:
            try:
                raise exc
            except Exception:
                app.quiet_handle_error(srv, None, ('127.0.0.1', 50000))
        return printed.called

    def test_main_sets_it_on_the_server(self):
        main = (ROOT / 'engine' / 'app.py').read_text('utf-8').split('\ndef main():', 1)[1]
        self.assertIn('srv.handle_error = quiet_handle_error.__get__(srv)', main)

    def test_hang_ups_are_quiet(self):
        for exc in (BrokenPipeError(32, 'Broken pipe'), ConnectionResetError(54, 'reset'), ConnectionAbortedError(53, 'abort')):
            self.assertFalse(self._error(exc), exc)

    def test_other_errors_are_printed(self):
        self.assertTrue(self._error(ValueError('real problem')))


class Pairing(unittest.TestCase):
    def test_shellix_announces(self):
        """The PS5's search broadcast never reaches an iOS app: pairing and send-back announce themselves (DT_ANNOUNCE)."""
        src = (ROOT / 'engine' / 'app.py').read_text('utf-8')
        self.assertIn("DT_ANNOUNCE = MAC or SHELLIX or ", src)

    def test_job_pair_announces_on_shellix(self):
        seen = {}

        class P:
            stdout = iter([json.dumps({'type': 'paired'}) + '\n'])

            def wait(self):
                return 0

        def spawn(args, env=None, stdin_text=None):
            seen['opts'] = json.loads(stdin_text)
            return P()
        relay = type('R', (), {'port': 9999})()
        with patch.object(app, 'SHELLIX', True), patch.object(app, 'MAC', False), patch.object(app, 'DT_ANNOUNCE', True), \
                patch.object(app, 'spawn', spawn), \
                patch.object(app, 'relay', lambda: relay), patch.object(app, 'stage', lambda *a, **k: None), \
                patch.object(app, 'refresh_paired', lambda: None), patch.object(app, 'log', lambda *a: None), \
                patch.object(app, 'refused_key_request', lambda *a, **k: None), \
                patch.dict(app.STATE, {'console': dict(CONSOLE)}), \
                patch.object(app, 'prefix_path', lambda: Path(tempfile.gettempdir()) / 'sg-test' / 'pairing.bin'):
            app.job_pair()
        self.assertIs(seen['opts'].get('announce'), True)
        self.assertEqual(seen['opts']['ps5Ip'], '192.0.2.10')

    def test_bind_any(self):
        with patch.dict(os.environ, {'DT_BIND_ANY': '1'}):
            self.assertTrue(dt_pair.bind_any())

    def test_announce_answers_the_ps5_by_unicast(self):
        stop = threading.Event()
        sent = []

        class Sock:
            def sendto(self, data, address):
                sent.append((data, address))
                stop.set()
        reply = dt_pair.discovery_reply(b'SRCH', '0.0.0.0', '14400005', 1004)
        with patch.object(threading.Event, 'wait', lambda self, t=None: self.is_set()):
            dt_pair.announce(Sock(), '192.0.2.10', reply, stop)
        self.assertEqual(sent[0][1], ('192.0.2.10', 49152))
        self.assertIn(b'host-type:PS5', sent[0][0])
        self.assertIn(b'host-request-port:1004', sent[0][0])

    def test_pairing_listener_announces_when_told(self):
        """A real pairing listener on high ports: with "announce" it sends its answer to the PS5 without a search."""
        ps5 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        ps5.bind(('127.0.0.1', 0))
        ps5.settimeout(5)
        port = ps5.getsockname()[1]
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            free_tcp = s.getsockname()[1]
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.bind(('127.0.0.1', 0))
            free_udp = s.getsockname()[1]
        opts = {'ps5Ip': '127.0.0.1', 'hostId': 'aabbccddeeff', 'systemVersion': '14400005', 'oracleHost': '127.0.0.1',
                'oraclePort': 9, 'prefixPath': str(Path(tempfile.gettempdir()) / 'sg-test-prefix.bin'), 'duration': 4,
                'announce': True}

        def to_test_port(sock, ps5_ip, reply, stop):     # the PS5's search port, as if it were the one it searched from
            while not stop.wait(0.2):
                sock.sendto(reply, (ps5_ip, port))
        with patch.dict(os.environ, {'DT_BIND_ANY': '1'}), patch.object(dt_pair, 'announce', to_test_port):
            t = threading.Thread(target=lambda: self.assertRaises(TimeoutError, dt_pair.pair, opts, free_udp, free_tcp,
                                                                  '127.0.0.1'), daemon=True)
            t.start()
            try:
                data, _ = ps5.recvfrom(4096)
            finally:
                ps5.close()
            t.join(10)
        self.assertIn(b'host-request-port:%d' % free_tcp, data)

    def test_sendback_announces_on_shellix(self):
        src = (ROOT / 'engine' / 'app.py').read_text('utf-8')
        self.assertIn("    if DT_ANNOUNCE:     # a Mac on Wi-Fi", src)
        self.assertIn("env['DT_CONSOLE_IP'] = c['host']", src)


class OwnPs5KeyFile(unittest.TestCase):
    """Save Garage iOS: with the key file, the user's own PS5 does the save crypto too, without an official build's
    token (which this version never has)."""
    def test_the_key_file_alone_turns_on_the_crypto(self):
        import relayworker
        keys = object()
        worker = {'mode': 'local', 'host': '192.168.1.50', 'keyPort': 9022, 'jobPort': 9023, 'use': 'first'}
        with patch.object(relayworker, 'load_token', return_value=None), patch.object(app, '_codec_keys', return_value=keys), \
                patch.dict(app.CFG, {'worker': worker}):
            own, use = app._own_worker()
        self.assertIs(own.keys, keys)
        self.assertEqual(use, 'first')

    def test_without_the_key_file_only_the_transfer_keys(self):
        worker = {'mode': 'local', 'host': '192.168.1.50', 'use': 'first'}
        with patch.object(app, '_codec_keys', return_value=None), patch.dict(app.CFG, {'worker': worker}):
            own, _ = app._own_worker()
        self.assertIsNone(own.keys)


class Probe(unittest.TestCase):
    def test_probe_without_broadcast_permission(self):
        """iOS may refuse SO_BROADCAST: the unicast probe of one PS5 goes on."""
        ps5 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        ps5.bind(('127.0.0.1', 0))
        port = ps5.getsockname()[1]

        def answer():
            data, addr = ps5.recvfrom(4096)
            ps5.sendto(b'HTTP/1.1 200 Ok\nhost-id:AABBCCDDEEFF\nhost-name:PS5\nsystem-version:14400005\n', addr)
        threading.Thread(target=answer, daemon=True).start()
        real = socket.socket.setsockopt

        def no_broadcast(self, level, opt, value):
            if opt == socket.SO_BROADCAST:
                raise PermissionError(1, 'Operation not permitted')
            return real(self, level, opt, value)
        try:
            with patch.object(socket.socket, 'setsockopt', no_broadcast):
                found = dt_discovery.discover_routes([('', '127.0.0.1')], 2, port)
        finally:
            ps5.close()
        self.assertEqual([c['hostId'] for c in found], ['AABBCCDDEEFF'])


class Launcher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.L = load_launcher()

    def test_valid_ip(self):
        L = self.L
        self.assertEqual(L.valid_ip(' 192.168.1.50 '), '192.168.1.50')
        for bad in ('192.168.1.255', '127.0.0.1', '0.0.0.0', '239.1.1.1', '192.168.1', 'ps5', ''):
            self.assertIsNone(L.valid_ip(bad), bad)

    def test_options(self):
        o = self.L.options(['192.168.1.50', '--port', '7300', '--no-keepalive', '--skip-check'])
        self.assertEqual(o, {'ip': '192.168.1.50', 'port': 7300, 'keepalive': 0, 'check': False, 'lan': True,
                             'crypto': None, 'cryptoIp': None})
        self.assertFalse(self.L.options(['--local-only'])['lan'])
        self.assertEqual(self.L.options([])['keepalive'], 3600)
        for bad in (['nope'], ['--port'], ['--port', '80'], ['--what']):
            with self.assertRaises(SystemExit):
                self.L.options(bad)

    def test_check_port(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            s.listen(1)
            port = s.getsockname()[1]
            self.assertIsNotNone(self.L.check_port('TCP', port, '127.0.0.1'))
        self.assertIsNone(self.L.check_port('TCP', port, '127.0.0.1'))

    def test_probe_asks_again_while_ios_asks_for_permission(self):
        answers = [None, {'name': 'PS5'}]
        with patch.object(self.L, 'probe', lambda ip: answers.pop(0)), patch.object(self.L.time, 'sleep') as sleep, \
                patch.object(self.L, 'say') as say:
            self.assertEqual(self.L.probe_patiently('192.168.1.50'), {'name': 'PS5'})
        sleep.assert_called_once()
        self.assertIn('tap Allow', say.call_args_list[0].args[0])

    def test_probe_gives_up(self):
        with patch.object(self.L, 'probe', lambda ip: None), patch.object(self.L.time, 'sleep') as sleep, \
                patch.object(self.L, 'say'):
            self.assertIsNone(self.L.probe_patiently('192.168.1.50', tries=3))
        self.assertEqual(sleep.call_count, 2)

    def test_old_data_moves_once(self):
        """The package was called save-garage and kept its data in ~/.local/share/SaveGarage: it moves over once."""
        with tempfile.TemporaryDirectory() as d:
            old, new = Path(d) / 'SaveGarage', Path(d) / 'save-garage-ios'
            (old / 'consoles').mkdir(parents=True)
            (old / 'last_console.json').write_text('{}')
            env = {k: v for k, v in os.environ.items() if k != 'SAVEGARAGE_DATA'}
            with patch.dict(os.environ, env, clear=True), patch.object(self.L, 'DATA', new), \
                    patch.object(self.L, 'OLD_DATA', old), patch.object(self.L, 'say'):
                self.L.move_old_data()
                self.assertFalse(old.exists())
                self.assertTrue((new / 'last_console.json').is_file())
                old.mkdir()                                     # a new data folder is never overwritten
                self.L.move_old_data()
                self.assertTrue(old.exists())

    def test_required_ports(self):
        self.assertEqual([(k, p) for k, p, _ in self.L.PS5_PORTS], [('TCP', 1004), ('TCP', 1005), ('UDP', 1006)])

    def test_settings_remember_the_ps5(self):
        with tempfile.TemporaryDirectory() as d, patch.object(self.L, 'DATA', Path(d)), \
                patch.object(self.L, 'SETTINGS', Path(d) / 'shellix.json'):
            self.L.save_settings({'ps5Ip': '192.168.1.50'})
            self.assertEqual(self.L.load_settings(), {'ps5Ip': '192.168.1.50'})


class LocalEncryption(unittest.TestCase):
    """--local-encryption, --encryption-ps5 and --no-local-encryption: the launcher sets the page's "Use my own
    jailbroken PS5" in config.json, gets the key file and checks the helper."""
    @classmethod
    def setUpClass(cls):
        cls.L = load_launcher()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.cfg, self.keys = d / 'config.json', d / 'xbox' / 'keys.json'
        self.patches = [patch.object(self.L, 'DATA', d), patch.object(self.L, 'CONFIG', self.cfg),
                        patch.object(self.L, 'KEY_FILE', self.keys), patch.object(self.L, 'say')]
        for x in self.patches:
            x.start()

    def tearDown(self):
        for x in reversed(self.patches):
            x.stop()
        self.tmp.cleanup()

    def test_options(self):
        L = self.L
        self.assertEqual((L.options(['--local-encryption'])['crypto'], L.options(['--local-encryption'])['cryptoIp']), (True, None))
        o = L.options(['192.168.1.50', '--encryption-ps5', '192.168.1.60'])
        self.assertEqual((o['ip'], o['crypto'], o['cryptoIp']), ('192.168.1.50', True, '192.168.1.60'))
        self.assertIs(L.options(['--no-local-encryption'])['crypto'], False)
        for bad in (['--encryption-ps5'], ['--encryption-ps5', 'ps5'], ['--encryption-ps5', '8.8.8.8']):
            with self.assertRaises(SystemExit):
                L.options(bad)

    def test_turning_it_on_keeps_the_sign_in_and_is_private(self):
        self.cfg.write_text(json.dumps({'garlicSaves': {'key': 'k'}, 'workerLast': {'host': '192.168.1.9'}}))
        self.assertTrue(self.L.set_worker('192.168.1.60'))
        cfg = json.loads(self.cfg.read_text())
        self.assertEqual(cfg['garlicSaves'], {'key': 'k'})
        self.assertEqual(cfg['worker'], {'mode': 'local', 'host': '192.168.1.60', 'keyPort': 9022, 'jobPort': 9023,
                                         'use': 'first'})
        self.assertNotIn('workerLast', cfg)
        self.assertEqual(self.cfg.stat().st_mode & 0o777, 0o600)
        self.assertEqual(app.worker_form(dict(cfg['worker']))['host'], '192.168.1.60')    # what the page would accept

    def test_turning_it_off_keeps_the_address_for_next_time(self):
        self.L.set_worker('192.168.1.60')
        self.L.clear_worker()
        cfg = json.loads(self.cfg.read_text())
        self.assertNotIn('worker', cfg)
        self.assertEqual(cfg['workerLast']['host'], '192.168.1.60')

    def test_an_unreadable_config_is_left_alone(self):
        self.cfg.write_text('{not json')
        self.assertFalse(self.L.set_worker('192.168.1.60'))
        self.assertEqual(self.cfg.read_text(), '{not json')

    def test_the_key_file_is_fetched_when_missing_and_the_helper_checked(self):
        o = self.L.options(['--encryption-ps5', '192.168.1.60'])
        with patch.object(self.L, 'fetch_key_file', return_value=None) as fetch, \
                patch.object(self.L, 'check_helper', return_value=(True, 'ok')) as check:
            self.L.local_encryption(o, '192.168.1.50')
        fetch.assert_called_once()
        check.assert_called_once_with('192.168.1.60')
        self.assertEqual(json.loads(self.cfg.read_text())['worker']['host'], '192.168.1.60')

    def test_without_an_address_the_ps5_you_play_on_is_offered(self):
        o = self.L.options(['--local-encryption'])
        with patch.object(self.L.sys.stdin, 'isatty', return_value=False), \
                patch.object(self.L, 'fetch_key_file', return_value=None), patch.object(self.L, 'check_helper', return_value=(True, '')):
            self.L.local_encryption(o, '192.168.1.50')
        self.assertEqual(json.loads(self.cfg.read_text())['worker']['host'], '192.168.1.50')

    def test_the_key_file_check_uses_the_published_values(self):
        import xboxsave
        self.keys.parent.mkdir(parents=True)
        self.keys.write_text('{}')
        self.assertFalse(self.L.key_file_ok())
        self.assertEqual(self.L.engine_module('xboxsave').KEYS_SOURCE_SHA256, xboxsave.KEYS_SOURCE_SHA256)


class ControlC(unittest.TestCase):
    def test_control_c_stops_the_service_without_a_traceback(self):
        import signal
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            with socket.socket() as s:
                s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]
            env = dict(os.environ, SAVEGARAGE_NO_BROWSER='1', SAVEGARAGE_PORT=str(port), SAVEGARAGE_DATA=d,
                       SAVEGARAGE_HOME=d)
            p = subprocess.Popen([sys.executable, str(ROOT / 'engine' / 'main.py')], env=env, cwd=d, text=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                deadline = time.time() + 60
                while time.time() < deadline and 'running' not in p.stdout.readline():
                    pass
                time.sleep(0.5)
                p.send_signal(signal.SIGINT)
                _, err = p.communicate(timeout=30)
            finally:
                if p.poll() is None:
                    p.kill(); p.communicate()
        self.assertEqual(p.returncode, 0)
        self.assertNotIn('Traceback', err)
        self.assertNotIn('KeyboardInterrupt', err)


if __name__ == '__main__':
    unittest.main()
