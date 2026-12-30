# SPDX-License-Identifier: MIT
# Copyright (C) 2026 Avnet
"""The dashboard Lambda's portal mode (dashboard/portal.py), against a fake /IOTCONNECT."""
import base64
import json
from pathlib import Path
import sys
import unittest
import urllib.error
import urllib.parse
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))

from iotc_client import IoTConnectError  # noqa: E402
import lambda_function  # noqa: E402
import portal  # noqa: E402

PARENT = 'A2F04FA8-2CA8-4E51-B5E7-D3755C5EB9EE'
ROLE = '96E2E3BD-00F8-47E2-ABA0-5D03117489D0'
TEMPLATE = '66E2D884-9388-432C-A2A3-24310C62CEBA'
CERT = '-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----'


def make_token(entity_guid, email='ann@example.com'):
    claims = {'user': {'userId': email, 'entityGuid': entity_guid, 'roleName': 'User'}}
    body = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip('=')
    return 'h.%s.s' % body


class FakeIotc:
    """Stands in for both the admin client and a signed-in person's client."""

    def __init__(self):
        self.entities_list = [
            {'guid': PARENT, 'name': 'VENTUNO-Rover-Portal', 'parentEntityGuid': 'ROOT'},
            {'guid': 'E-ANN', 'name': 'AcmeSmith', 'parentEntityGuid': PARENT},
            {'guid': 'E-OTHER', 'name': 'Avnet', 'parentEntityGuid': None},
        ]
        self.devices_by_uid = {'rover-ann': {'guid': 'D-ANN', 'uniqueId': 'rover-ann', 'entityGuid': 'E-ANN',
                                            'cpId': 'CPID1', 'clientId': 'rover-ann', 'deviceTemplateAuthType': 7},
                               'rover-lab': {'guid': 'D-LAB', 'uniqueId': 'rover-lab', 'entityGuid': 'E-OTHER'}}
        self.visible = []
        self.calls = []
        self.user_error = None
        self.token = None

    def login(self, user, password):
        self.calls.append(('login', user))
        return {'access_token': 'tok-' + user, 'expires_in': 3600}

    def entities(self):
        return {'data': self.entities_list}

    def devices(self):
        return {'data': self.visible}

    def templates(self):
        return {'data': [{'guid': TEMPLATE, 'code': 'vqrover'}]}

    def timezones(self):
        return {'data': [{'guid': 'TZ-C', 'name': '(UTC-06:00) Central Time (US & Canada)'},
                         {'guid': 'TZ-E', 'name': '(UTC-05:00) Eastern Time (US & Canada)'}]}

    def create_entity(self, name, parent):
        self.calls.append(('create_entity', name, parent))
        return {'data': [{'entityGuid': 'E-NEW'}]}

    def delete_entity(self, guid):
        self.calls.append(('delete_entity', guid))
        return {}

    def create_user(self, email, first, last, role, entity, timezone_guid=None, password=None):
        self.calls.append(('create_user', email, first, last, role, entity, timezone_guid, password))
        if self.user_error:
            raise IoTConnectError(self.user_error)
        return {'data': [{'newId': 'U-NEW'}]}

    def create_device(self, duid, name, template, entity, certificate=None, extra=None):
        self.calls.append(('create_device', duid, name, template, entity, certificate, extra))
        self.devices_by_uid[duid] = {'guid': 'D-NEW', 'uniqueId': duid, 'entityGuid': entity,
                                     'cpId': 'CPID1', 'clientId': duid, 'deviceTemplateAuthType': 7}
        return {}

    def device_by_unique_id(self, duid):
        if duid not in self.devices_by_uid:
            raise IoTConnectError('GET Device/uniqueId -> HTTP 404')
        return self.devices_by_uid[duid]

    def delete_device(self, guid):
        self.calls.append(('delete_device', guid))
        return {}


def event(method, path, body=None, token=None, headers=None, qs=None):
    h = dict(headers or {})
    if token:
        h['Authorization'] = 'Bearer ' + token
    return {'requestContext': {'http': {'method': method, 'path': path, 'sourceIp': '203.0.113.9'}},
            'headers': h, 'queryStringParameters': qs,
            'body': json.dumps(body) if body is not None else None}


def call(ev):
    out = lambda_function.lambda_handler(ev, None)
    return out['statusCode'], json.loads(out['body'] or '{}')


class PortalModeTest(unittest.TestCase):
    def setUp(self):
        self.iotc = FakeIotc()
        patches = [
            patch.object(portal, 'SECRET_ID', 'xgoduck-portal/iotconnect'),
            patch.object(portal, 'PORTAL_PARENT', PARENT),
            patch.object(portal, 'USER_ROLE', ROLE),
            patch.object(portal, 'TEMPLATE_GUID', TEMPLATE),
            patch.object(portal, 'SIGNUP_CODE', ''),
            patch.object(portal, 'TURNSTILE_SITE_KEY', ''),
            patch.object(portal, '_tz_cache', None),
            patch.object(portal, 'creds', lambda: {'solution_key': 'SK', 'env': 'poc', 'pf': 'aws',
                                                   'admin_user': 'admin@x', 'admin_pass': 'pw',
                                                   'turnstile_secret': 'TS-SECRET'}),
            patch.object(portal, 'admin', lambda: self.iotc),
            patch.object(portal, 'client', lambda user_token=None: self.iotc),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def signup_body(self, **over):
        body = {'firstName': 'Bea', 'lastName': 'Smith', 'email': 'bea@acme.com', 'company': 'Acme',
                'password': 'Quack1234', 'tz': 'America/New_York'}
        body.update(over)
        return body

    def test_config_reports_portal_mode(self):
        self.assertEqual(call(event('GET', '/api/dash/config')), (200, {'portal': True, 'signupCode': False, 'captcha': ''}))
        with patch.object(portal, 'TURNSTILE_SITE_KEY', '0x4AAA-site'):
            self.assertEqual(call(event('GET', '/api/dash/config'))[1]['captcha'], '0x4AAA-site')

    def test_signup_creates_entity_and_user_then_signs_in(self):
        with patch('builtins.print') as log:
            status, out = call(event('POST', '/api/dash/signup', self.signup_body()))
        self.assertEqual(status, 200)
        # "AcmeSmith" is taken, so the new entity gets a number.
        self.assertEqual(out, {'entity': 'AcmeSmith2', 'token': 'tok-bea@acme.com'})
        self.assertIn(('create_entity', 'AcmeSmith2', PARENT), self.iotc.calls)
        self.assertIn(('create_user', 'bea@acme.com', 'Bea', 'Smith', ROLE, 'E-NEW', 'TZ-E', 'Quack1234'),
                      self.iotc.calls)
        lead = json.loads(log.call_args_list[-1].args[0])
        self.assertEqual((lead['event'], lead['company'], lead['ip']), ('signup', 'Acme', '203.0.113.9'))
        self.assertNotIn('Quack1234', str(log.call_args_list))

    def test_signup_validation(self):
        for over, status in (({'password': 'short'}, 400), ({'email': 'nope'}, 400), ({'lastName': ''}, 400)):
            self.assertEqual(call(event('POST', '/api/dash/signup', self.signup_body(**over)))[0], status)
        self.assertEqual([c for c in self.iotc.calls if c[0] == 'create_entity'], [])

    def test_signup_code(self):
        with patch.object(portal, 'SIGNUP_CODE', 'ROVER26'), patch('builtins.print'):
            self.assertEqual(call(event('POST', '/api/dash/signup', self.signup_body()))[0], 403)
            self.assertEqual(call(event('POST', '/api/dash/signup', self.signup_body(code='ROVER26')))[0], 200)

    def test_signup_captcha(self):
        sent = []

        class Reply:
            def __init__(self, body):
                self.body = body

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return self.body

        def fake_urlopen(req, timeout=None):
            sent.append((req.full_url, urllib.parse.parse_qs(req.data.decode())))
            ok = sent[-1][1]['response'] == ['good-token']
            return Reply(json.dumps({'success': ok, 'error-codes': [] if ok else ['invalid-input-response']}).encode())

        creates = lambda: [c for c in self.iotc.calls if c[0] == 'create_entity']
        with patch.object(portal, 'TURNSTILE_SITE_KEY', '0x4AAA-site'), patch('builtins.print'), \
                patch.object(portal.urllib.request, 'urlopen', fake_urlopen):
            self.assertEqual(call(event('POST', '/api/dash/signup', self.signup_body()))[0], 400)
            self.assertEqual(call(event('POST', '/api/dash/signup', self.signup_body(captcha='bad')))[0], 403)
            self.assertEqual(creates(), [])
            self.assertEqual(call(event('POST', '/api/dash/signup', self.signup_body(captcha='good-token')))[0], 200)
        self.assertEqual(len(creates()), 1)
        url, form = sent[-1]
        self.assertEqual(url, portal.TURNSTILE_VERIFY_URL)
        self.assertEqual(form, {'secret': ['TS-SECRET'], 'response': ['good-token'], 'remoteip': ['203.0.113.9']})

    def test_signup_captcha_unreachable(self):
        def down(req, timeout=None):
            raise urllib.error.URLError('timed out')
        with patch.object(portal, 'TURNSTILE_SITE_KEY', '0x4AAA-site'), patch('builtins.print'), \
                patch.object(portal.urllib.request, 'urlopen', down):
            self.assertEqual(call(event('POST', '/api/dash/signup', self.signup_body(captcha='t')))[0], 503)
        self.assertEqual([c for c in self.iotc.calls if c[0] == 'create_entity'], [])

    def test_existing_email_removes_the_new_entity(self):
        self.iotc.user_error = 'POST /User -> HTTP 400: {"message":"User already exists"}'
        with patch('builtins.print'):
            status, out = call(event('POST', '/api/dash/signup', self.signup_body()))
        self.assertEqual(status, 409)
        self.assertIn('already exists', out['error'])
        self.assertIn(('delete_entity', 'E-NEW'), self.iotc.calls)

    def test_signup_cap(self):
        with patch.object(portal, 'MAX_SIGNUPS', 1):
            self.assertEqual(call(event('POST', '/api/dash/signup', self.signup_body()))[0], 503)

    def test_login_ignores_the_browsers_solution_key(self):
        status, out = call(event('POST', '/api/dash/login', {'email': 'ann@example.com', 'password': 'x',
                                                             'solutionKey': 'OTHER', 'env': 'prod'}))
        self.assertEqual((status, out), (200, {'token': 'tok-ann@example.com'}))
        status, _ = call(event('POST', '/api/dash/login', {'email': 'ann@example.com', 'password': 'x'}))
        self.assertEqual(status, 200)

    def test_me(self):
        status, out = call(event('GET', '/api/dash/me', token=make_token('E-ANN')))
        self.assertEqual(status, 200)
        self.assertEqual((out['entity'], out['canManageDevices'], out['siteAccount']), ('AcmeSmith', True, True))
        with patch('builtins.print'):
            out = call(event('GET', '/api/dash/me', token=make_token('E-OTHER')))[1]
        self.assertEqual((out['canManageDevices'], out['siteAccount']), (True, False))

    def test_add_device_in_own_entity(self):
        body = {'uniqueId': 'rover-bea', 'displayName': 'Bea rover', 'certificate': CERT}
        with patch('builtins.print'):
            status, out = call(event('POST', '/api/dash/device/add', body, make_token('E-ANN')))
        self.assertEqual(status, 200)
        self.assertIn(('create_device', 'rover-bea', 'Bea rover', TEMPLATE, 'E-ANN', CERT,
                       {}), self.iotc.calls)
        self.assertEqual(out['config'], {'ver': '2.1', 'pf': 'aws', 'cpid': 'CPID1', 'env': 'poc',
                                         'uid': 'rover-bea', 'did': 'rover-bea', 'at': 7,
                                         'disc': 'https://awsdiscovery.iotconnect.io'})

    def test_add_device_checks(self):
        tok = make_token('E-ANN')
        self.assertEqual(call(event('POST', '/api/dash/device/add',
                                    {'uniqueId': 'bad id!', 'certificate': CERT}, tok))[0], 400)
        self.assertEqual(call(event('POST', '/api/dash/device/add',
                                    {'uniqueId': 'rover-bea', 'certificate': 'junk'}, tok))[0], 400)
        self.iotc.visible = [{}, {}, {}]
        self.assertEqual(call(event('POST', '/api/dash/device/add',
                                    {'uniqueId': 'rover-bea', 'certificate': CERT}, tok))[0], 409)
        self.assertEqual([c for c in self.iotc.calls if c[0] == 'create_device'], [])

    def test_remove_only_own_device(self):
        tok = make_token('E-ANN')
        self.assertEqual(call(event('POST', '/api/dash/device/remove', {'uniqueId': 'rover-lab'}, tok))[0], 404)
        self.assertEqual(call(event('POST', '/api/dash/device/remove', {'uniqueId': 'nope'}, tok))[0], 502)
        with patch('builtins.print'):
            self.assertEqual(call(event('POST', '/api/dash/device/remove', {'uniqueId': 'rover-ann'}, tok)),
                             (200, {'removed': 'rover-ann'}))
        self.assertEqual([c for c in self.iotc.calls if c[0] == 'delete_device'], [('delete_device', 'D-ANN')])

    def test_device_config_again(self):
        status, out = call(event('GET', '/api/dash/device/config', token=make_token('E-ANN'),
                                 qs={'uniqueId': 'rover-ann'}))
        self.assertEqual((status, out['uid'], out['cpid']), (200, 'rover-ann', 'CPID1'))

    def test_short_entity_lookup_is_retried_before_refusing(self):
        # /IOTCONNECT once answered without the sign-up's entity, and the owner was told the account wasn't made here.
        full, answers = self.iotc.entities_list, []

        def entities():
            answers.append(len(answers))
            return {'data': [e for e in full if e['guid'] != 'E-ANN'] if len(answers) == 1 else full}

        self.iotc.entities = entities
        with patch('builtins.print'):
            status, out = call(event('GET', '/api/dash/device/config', token=make_token('E-ANN'),
                                     qs={'uniqueId': 'rover-ann'}))
        self.assertEqual(status, 200, out)
        self.assertEqual(len(answers), 2)

    def console_login(self):
        """An /IOTCONNECT console login (here an admin outside the sign-up parent) and an admin login that may only
        read the entity list, so any other use of it fails the test."""
        iotc = self.iotc

        class EntitiesOnly:
            def __getattr__(self, name):
                if name != 'entities':
                    raise AssertionError('admin login used for ' + name)
                return iotc.entities

        return make_token('E-OTHER', 'admin@example.com'), patch.object(portal, 'admin', EntitiesOnly)

    def test_console_login_manages_any_rover_with_its_own_access(self):
        tok, admin_only_lists = self.console_login()
        self.iotc.visible = [{}, {}, {}, {}]  # past the sign-up limit: it doesn't apply
        with admin_only_lists, patch('builtins.print') as printed:
            status, out = call(event('POST', '/api/dash/device/add', {'uniqueId': 'rover-zed', 'certificate': CERT}, tok))
            self.assertEqual(status, 200, out)
            # Another entity's rover: /IOTCONNECT lets this login see it, so it can configure and remove it.
            self.assertEqual(call(event('GET', '/api/dash/device/config', token=tok, qs={'uniqueId': 'rover-ann'}))[0],
                             200)
            self.assertEqual(call(event('POST', '/api/dash/device/remove', {'uniqueId': 'rover-ann'}, tok)),
                             (200, {'removed': 'rover-ann'}))
            status, out = call(event('GET', '/api/dash/device/config', token=tok, qs={'uniqueId': 'nope'}))
            self.assertEqual((status, out['error']), (404, 'No such rover in your account.'))
        self.assertIn(('create_device', 'rover-zed', 'rover-zed', TEMPLATE, 'E-OTHER', CERT,
                       {}), self.iotc.calls)
        self.assertIn(('delete_device', 'D-ANN'), self.iotc.calls)
        logged = [json.loads(a[0]) for a, _ in printed.call_args_list if a and str(a[0]).startswith('{')]
        self.assertIn({'event': 'console-account', 'entityGuid': 'E-OTHER', 'entityFound': True,
                       'parentEntityGuid': None, 'entitiesListed': 3}, logged)

    def test_console_login_refused_by_iotconnect_is_reported(self):
        tok, admin_only_lists = self.console_login()

        def refuse(*args, **kwargs):
            raise IoTConnectError('DELETE Device -> HTTP 403: not allowed')

        self.iotc.delete_device = refuse
        with admin_only_lists, patch('builtins.print'):
            status, out = call(event('POST', '/api/dash/device/remove', {'uniqueId': 'rover-ann'}, tok))
        self.assertEqual(status, 502)
        self.assertIn('not allowed', out['error'])

class TelemetryAndCommandTest(unittest.TestCase):
    """The routes the dashboard polls and sends through, in bring-your-own-account mode."""
    HEADERS = {'X-Iotc-Solution-Key': 'k', 'X-Iotc-Env': 'e'}

    def call(self, reply, *args, **kwargs):
        sent = []

        class Client:
            urls = {'deviceBaseUrl': 'https://device/api/v2.1', 'telemetryBaseUrl': 'https://telemetry/api/v2.1'}

            def _req(self, method, url, body=None):
                sent.append((method, url, body))
                return reply
        with patch.object(portal, 'SECRET_ID', ''), patch('builtins.print'), \
                patch.object(lambda_function, 'iotc_client', lambda *a: Client()):
            return call(event(*args, token='t', headers=self.HEADERS, **kwargs)), sent

    def test_newest_rover_message_and_its_results(self):
        def item(second, attr):
            return {'dTime': '2026-12-29T10:00:%02dZ' % second, 'attr': attr}
        feed = {'data': {'feed': [item(9, {'drv': 1, 'cmd': 'stop', 'cmd_result': 'ok: stopped', 'up': 9}),
                                  item(5, {'drv': 1, 'cmd': 'left 50 100', 'up': 5}),
                                  item(12, {'other': 1})]}}
        (status, out), _ = self.call(feed, 'GET', '/api/dash/telemetry', qs={'guid': 'G', 'duid': 'rover-ann'})
        self.assertEqual((status, out['latest']['up'], out['time']), (200, 9, '2026-12-29T10:00:09Z'))
        self.assertEqual([(h['cmd'], h['cmd_result']) for h in out['history']],
                         [('left 50 100', None), ('stop', 'ok: stopped')])

    def test_command_tag(self):
        body = {'deviceGuid': 'D', 'commandGuid': 'C', 'value': '50 1000', 'cmdId': 'abcdef1234'}
        (status, out), sent = self.call({}, 'POST', '/api/dash/command', body)
        self.assertEqual((status, out), (200, {'sent': True, 'tagged': True}))
        self.assertRegex(sent[0][2]['parameterValue'], r'^50 1000 #abcdef1234@\d{13}$')
        body.pop('cmdId')
        (_, out), sent = self.call({}, 'POST', '/api/dash/command', body)
        self.assertEqual((out['tagged'], sent[0][2]['parameterValue']), (False, '50 1000'))


class BringYourOwnAccountTest(unittest.TestCase):
    def test_portal_routes_are_off_and_login_needs_a_solution_key(self):
        with patch.object(portal, 'SECRET_ID', ''):
            self.assertEqual(call(event('GET', '/api/dash/config'))[1], {'portal': False, 'signupCode': False, 'captcha': ''})
            self.assertEqual(call(event('POST', '/api/dash/signup', {}))[0], 404)
            self.assertEqual(call(event('POST', '/api/dash/login', {'email': 'a@b.c', 'password': 'x'}))[0], 400)
            self.assertEqual(call(event('GET', '/api/dash/me', token='t',
                                        headers={'X-Iotc-Solution-Key': 'k', 'X-Iotc-Env': 'e'}))[0], 404)


if __name__ == '__main__':
    unittest.main()
