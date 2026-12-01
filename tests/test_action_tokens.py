# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from action_tokens import issue, verify, phone_context
from command_policy import Context, Policy, Denied
from state_engine import Engine


class ActionTokenTests(unittest.TestCase):
    def setUp(self):
        self.key = b'x' * 32
        self.now = datetime.now(timezone.utc)
        self.user = 'a' * 32
        self.other = 'b' * 32
        self.policy = Policy('p1', frozenset({self.user}), frozenset({self.other}), frozenset())
        self.context = phone_context(self.user)
        self.occurrence = Engine().add('p1', 'morning', self.now)

    def token(self):
        return issue(self.key, self.policy, self.user, 'acknowledge', self.occurrence, self.now)

    def check(self, token, context=None, now=None, key=None, policy=None):
        return verify(key or self.key, token, policy or self.policy,
                      context or self.context, now or self.now)

    def test_roundtrip_and_stable_request(self):
        token = self.token()
        request = self.check(token)
        self.assertEqual(request, self.check(token))
        self.assertEqual(request['occurrence'], self.occurrence)
        self.assertEqual(request['action'], 'acknowledge')
        self.assertNotEqual(request['request_id'], self.check(self.token())['request_id'])

    def test_tampered_payload_and_signature(self):
        token = self.token()
        for index in (5, len(token)-5):
            replacement = 'A' if token[index] != 'A' else 'B'
            with self.assertRaises(Denied):
                self.check(token[:index] + replacement + token[index+1:])

    def test_wrong_recipient_even_if_authorized(self):
        with self.assertRaises(Denied):
            self.check(self.token(), phone_context(self.other))

    def test_missing_identity_and_wrong_channel(self):
        for value in (None, '', 'unverified', {'user_id': self.user}):
            with self.assertRaises(Denied):
                phone_context(value)
        with self.assertRaises(Denied):
            self.check(self.token(), Context(self.user, 'dashboard'))

    def test_expiration_and_future(self):
        token = self.token()
        for now in (self.now + timedelta(minutes=15), self.now - timedelta(seconds=1)):
            with self.assertRaises(Denied):
                self.check(token, now=now)

    def test_key_rotation_invalidates(self):
        with self.assertRaises(Denied):
            self.check(self.token(), key=b'y'*32)

    def test_revoked_authorization(self):
        with self.assertRaises(Denied):
            self.check(self.token(), policy=Policy('p1', frozenset(), frozenset(), frozenset()))

    def test_malformed_and_oversized_tokens(self):
        for value in ('FM1_', 'FM1_a.b', 'FM1_' + 'x'*2048, None):
            with self.assertRaises(Denied):
                self.check(value)

    def test_issuer_rejects_wrong_profile_or_recipient(self):
        with self.assertRaises(Denied):
            issue(self.key, self.policy, 'c'*32, 'acknowledge', self.occurrence, self.now)
        with self.assertRaises(Denied):
            issue(self.key, self.policy, self.user, 'acknowledge',
                  Engine().add('p2', 'morning', self.now), self.now)
