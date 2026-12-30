# SPDX-License-Identifier: GPL-3.0-or-later
"""THE CERTIFICATE ANOTHER DEVICE IS TOLD TO TRUST, by the real openssl and over a real TLS connection.
Run by tests/smart/whole_programs.py (journey/core-programs.mjs).  Internal: under tests/, which no release carries."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class CertificateTests(unittest.TestCase):
    """serve.py's certificate: an authority of the machine's own, which a
    phone is told to trust once, and the server's, signed by it."""

    def setUp(self):
        import serve
        self.serve = serve
        self.td = tempfile.TemporaryDirectory()
        self.dir = self.td.name
        self.patch = patch.object(serve, 'TLS_DIR', self.dir)
        self.patch.start()
        self.quiet = patch('builtins.print')
        self.quiet.start()

    def tearDown(self):
        self.quiet.stop()
        self.patch.stop()
        self.td.cleanup()

    def f(self, name):
        return os.path.join(self.dir, name)

    def text(self, name):
        return subprocess.run(['openssl', 'x509', '-in', self.f(name), '-noout', '-text'],
                              capture_output=True, text=True, check=True).stdout

    def test_an_authority_and_a_certificate_it_signed(self):
        cert, key = self.serve.make_cert()
        self.assertEqual((cert, key), (self.f('cert.pem'), self.f('key.pem')))
        for name in ('ca.pem', 'ca-key.pem', 'cert.pem', 'key.pem'):
            self.assertTrue(os.path.isfile(self.f(name)), name)
        for private in ('ca-key.pem', 'key.pem'):
            self.assertEqual(os.stat(self.f(private)).st_mode & 0o777, 0o600, private)
        # nothing of the making is left behind
        self.assertEqual(sorted(os.listdir(self.dir)), ['ca-key.pem', 'ca.pem', 'cert.pem', 'key.pem', 'names.txt'])
        # the chain the server sends: its own, then the authority
        pems = Path(cert).read_text().count('-----BEGIN CERTIFICATE-----')
        self.assertEqual(pems, 2)
        r = subprocess.run(['openssl', 'verify', '-CAfile', self.f('ca.pem'), cert],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        leaf = self.text('cert.pem')
        self.assertIn('CA:FALSE', leaf)
        self.assertIn('TLS Web Server Authentication', leaf)
        self.assertIn('DNS:localhost', leaf)
        self.assertIn('IP Address:127.0.0.1', leaf)
        # no longer than an iPhone accepts
        r = subprocess.run(['openssl', 'x509', '-in', cert, '-noout', '-checkend', str(826 * 86400)],
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0, 'it ends within 826 days')

    def test_the_authority_can_vouch_for_this_machine_only(self):
        self.serve.make_cert()
        ca = self.text('ca.pem')
        self.assertIn('CA:TRUE, pathlen:0', ca)
        self.assertIn('X509v3 Name Constraints: critical', ca)
        for permitted in ('DNS:localhost', 'DNS:local', 'DNS:ts.net', 'IP:192.168.0.0/255.255.0.0',
                          'IP:10.0.0.0/255.0.0.0', 'IP:172.16.0.0/255.240.0.0', 'IP:100.64.0.0/255.192.0.0',
                          'IP:127.0.0.0/255.0.0.0'):
            self.assertIn(permitted, ca)
        # and the server's certificate names nothing outside them
        self.assertFalse(self.serve._ip_permitted('8.8.8.8'))
        self.assertTrue(self.serve._ip_permitted('100.86.243.109'))
        self.assertTrue(self.serve._ip_permitted('192.168.1.20'))
        with patch.object(self.serve, 'cert_names', lambda: (['localhost', 'box', 'box.example.com'],
                                                             ['127.0.0.1', '192.168.1.20', '8.8.8.8'])):
            self.serve.make_cert(force=True)
        leaf = self.text('cert.pem')
        self.assertIn('IP Address:192.168.1.20', leaf)
        self.assertNotIn('8.8.8.8', leaf)
        self.assertNotIn('box.example.com', leaf)

    def test_kept_renewed_near_its_end_and_made_again_when_asked(self):
        self.serve.make_cert()
        ca, first = Path(self.f('ca.pem')).read_text(), Path(self.f('cert.pem')).read_text()
        self.serve.make_cert()
        self.assertEqual(Path(self.f('cert.pem')).read_text(), first, 'kept')
        with patch.object(self.serve, 'TLS_RENEW', 900 * 86400):
            self.serve.make_cert()
        second = Path(self.f('cert.pem')).read_text()
        self.assertNotEqual(second, first, 'near its end: made again')
        self.serve.make_cert(force=True)
        self.assertNotEqual(Path(self.f('cert.pem')).read_text(), second, 'asked: made again')
        self.assertEqual(Path(self.f('ca.pem')).read_text(), ca, 'the authority a phone trusts, never')

    def test_an_old_certificate_of_parsehs_own_is_replaced_once(self):
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-days', '3650', '-nodes',
                        '-keyout', self.f('key.pem'), '-out', self.f('cert.pem'),
                        '-subj', '/CN=box/O=Parseh'], capture_output=True, check=True)
        self.assertTrue(self.serve._made_here(self.f('cert.pem')))
        self.serve.make_cert()
        self.assertTrue(os.path.isfile(self.f('ca.pem')))
        r = subprocess.run(['openssl', 'verify', '-CAfile', self.f('ca.pem'), self.f('cert.pem')],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_certificate_put_there_by_hand_is_left_alone(self):
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-days', '90', '-nodes',
                        '-keyout', self.f('key.pem'), '-out', self.f('cert.pem'),
                        '-subj', '/CN=box.tail1234.ts.net'], capture_output=True, check=True)
        own = Path(self.f('cert.pem')).read_bytes()
        self.assertFalse(self.serve._made_here(self.f('cert.pem')))
        self.serve.make_cert()
        self.assertEqual(Path(self.f('cert.pem')).read_bytes(), own)
        self.assertEqual(sorted(os.listdir(self.dir)), ['cert.pem', 'key.pem'])
        self.assertIsNone(self.serve.authority_der())

    def test_the_server_speaks_it_and_hands_over_the_authority_alone(self):
        import http.client
        import ssl
        import threading
        serve = self.serve
        cert, key = serve.make_cert()
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert, key)
        with patch.object(serve.Handler, 'log_request', lambda *a, **k: None):
            srv = serve.Server(('127.0.0.1', 0), serve.Handler, ctx)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                # a client that trusts the authority and nothing else
                trust = ssl.create_default_context(cafile=self.f('ca.pem'))
                c = http.client.HTTPSConnection('localhost', srv.server_address[1], context=trust, timeout=30)
                c.request('GET', '/m/install/parseh-ca.crt')
                r = c.getresponse()
                body = r.read()
                self.assertEqual(r.status, 200)
                self.assertEqual(r.getheader('Content-Type'), 'application/x-x509-ca-cert')
                self.assertEqual(body, serve.authority_der())
                self.assertEqual(body, ssl.PEM_cert_to_DER_cert(Path(self.f('ca.pem')).read_text()))
                self.assertNotIn(b'PRIVATE KEY', body)
                c.request('GET', '/m/install/')
                r = c.getresponse()
                page = r.read().decode('utf-8')
                self.assertIn('href="/m/install/parseh-ca.crt"', page)
                c.close()
            finally:
                srv.shutdown()
                srv.server_close()
