"""Local verified HTTPS transport and denial tests with no real device or credentials."""
from datetime import datetime, timedelta, timezone
import importlib.util
import ipaddress
from pathlib import Path
import ssl
from tempfile import TemporaryDirectory
import unittest

if importlib.util.find_spec('homeassistant') is None:
    raise unittest.SkipTest('Home Assistant test environment not installed')

from aiohttp import ClientSession, web
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from custom_components.mupibox.api import MuPiBoxApiError, MuPiBoxAuthenticationError
from custom_components.mupibox.v1_api import MuPiBoxV1Client
from custom_components.mupibox.v1_trust import fetch_verified_ca, probe_device_key


class V1TlsRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'MuPiBox local test')])
        now = datetime.now(timezone.utc)
        certificate = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(minutes=5)).not_valid_after(now + timedelta(days=1))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False, key_encipherment=True, data_encipherment=False, key_agreement=False, key_cert_sign=True, crl_sign=True, encipher_only=False, decipher_only=False), critical=True)
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]), critical=False)
            .sign(key, hashes.SHA256()))
        self.ca = certificate.public_bytes(serialization.Encoding.PEM).decode('ascii')
        cert_path = Path(self.temp.name) / 'cert.pem'
        key_path = Path(self.temp.name) / 'key.pem'
        cert_path.write_text(self.ca)
        key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert_path, key_path)
        self.redirects = 0
        self.actions = 0
        app = web.Application()

        async def ca(_request):
            return web.Response(text=self.ca)

        async def state(request):
            if request.headers.get('Authorization') not in ('Bearer read-token', 'Bearer parent-token'):
                return web.json_response({'error': 'unauthorized'}, status=401)
            return web.json_response({'parental_app_time': dict(limit_active=True, limit_minutes=30, extension_minutes=0, used_seconds_today=1200, remaining_seconds_today=600)})

        async def action(request):
            if request.headers.get('Authorization') != 'Bearer parent-token':
                return web.json_response({'error': 'insufficient_scope'}, status=403)
            self.actions += 1
            return web.json_response({'success': True})

        async def redirect(_request):
            raise web.HTTPFound(location='/api/ha/v1/target')

        async def target(_request):
            self.redirects += 1
            return web.json_response({'ok': True})

        app.router.add_get('/api/ha/v1/tls/ca', ca)
        app.router.add_get('/api/ha/v1/state', state)
        app.router.add_post('/api/ha/v1/parental/app-time/action', action)
        app.router.add_get('/api/ha/v1/redirect', redirect)
        app.router.add_get('/api/ha/v1/target', target)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        self.addAsyncCleanup(self.runner.cleanup)
        site = web.TCPSite(self.runner, '127.0.0.1', 0, ssl_context=context)
        await site.start()
        self.port = self.runner.addresses[0][1]
        self.session = ClientSession()
        self.addAsyncCleanup(self.session.close)

    async def test_pinned_ca_and_scopes(self):
        fingerprint, digest = await probe_device_key('127.0.0.1', self.port)
        self.assertEqual(len(fingerprint), 64)
        self.assertEqual(await fetch_verified_ca(self.session, '127.0.0.1', self.port, digest), self.ca)
        with self.assertRaises(ValueError):
            await fetch_verified_ca(self.session, '127.0.0.1', self.port, bytes(32))
        read = MuPiBoxV1Client(self.session, '127.0.0.1', self.port, self.ca, 'read-token')
        self.assertEqual((await read.async_get_parental_app_time())['remaining_seconds_today'], 600)
        with self.assertRaises(MuPiBoxAuthenticationError):
            await read.async_parental_app_time_action('extend_games_today', 15)
        self.assertEqual(self.actions, 0)
        parent = MuPiBoxV1Client(self.session, '127.0.0.1', self.port, self.ca, 'parent-token')
        await parent.async_parental_app_time_action('extend_games_today', 15)
        self.assertEqual(self.actions, 1)
        with self.assertRaises(MuPiBoxApiError):
            await parent._v1('GET', 'redirect')
        self.assertEqual(self.redirects, 0)
