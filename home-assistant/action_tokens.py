# SPDX-License-Identifier: GPL-3.0-or-later
"""Reference signed notification action tokens; no live HA ingress.

Tokens provide integrity, not confidentiality or identity. Never log them.
The verifier requires independently authenticated platform context.
"""
import base64
import binascii
import hmac
import json
import re
import secrets
from command_policy import Context, Denied, parse
from state_engine import instant

PREFIX = 'FM1_'
MAX_TOKEN = 2048


def _key(key):
    if not isinstance(key, bytes) or len(key) < 32:
        raise Denied('Invalid signing key')
    return key


def _encode(value):
    return base64.urlsafe_b64encode(value).rstrip(b'=').decode('ascii')


def _decode(value):
    if not re.fullmatch(r'[A-Za-z0-9_-]+', value):
        raise Denied('Malformed action token')
    raw = base64.b64decode(value + '=' * (-len(value) % 4), altchars=b'-_', validate=True)
    if _encode(raw) != value:
        raise Denied('Noncanonical action token')
    return raw


def _signature(key, payload):
    return hmac.digest(_key(key), b'family-medication/action/v1:' + payload, 'sha256')


def issue(key, policy, recipient, action, occurrence, now):
    """Trusted notification issuer binds action to one configured recipient."""
    context = Context(recipient, 'phone')
    request = dict(schema_version=1, request_id=secrets.token_urlsafe(24),
                   profile=policy.profile, action=action, occurrence=occurrence,
                   issued_at=instant(now).isoformat(), hold_seconds=None)
    parse(request, policy, context, now)
    # Bind principal by keyed digest instead of exposing account ID in action.
    audience = hmac.digest(_key(key), b'family-medication/audience/v1:' + recipient.encode(), 'sha256').hex()
    payload = json.dumps(dict(audience=audience, request=request),
                         sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    token = PREFIX + _encode(payload) + '.' + _encode(_signature(key, payload))
    if len(token) > MAX_TOKEN:
        raise Denied('Action token too large')
    return token


def verify(key, token, policy, context, now):
    """Return immutable issued request only after MAC and audience validation."""
    _key(key)
    if not isinstance(context, Context) or context.channel != 'phone' or not isinstance(context.principal, str) or not context.principal:
        raise Denied('Trusted phone context required')
    if not isinstance(token, str) or not token.startswith(PREFIX) or len(token) > MAX_TOKEN:
        raise Denied('Malformed action token')
    try:
        body, tag = token[len(PREFIX):].split('.')
        payload, signature = _decode(body), _decode(tag)
        if not hmac.compare_digest(signature, _signature(key, payload)):
            raise Denied('Invalid action signature')
        data = json.loads(payload)
        if not isinstance(data, dict) or set(data) != {'audience', 'request'}:
            raise Denied('Invalid action payload')
        audience = hmac.digest(key, b'family-medication/audience/v1:' + context.principal.encode(), 'sha256').hex()
        if not isinstance(data['audience'], str) or not hmac.compare_digest(data['audience'], audience):
            raise Denied('Wrong action recipient')
        request = data['request']
        parse(request, policy, context, now)
        return request
    except (ValueError, TypeError, UnicodeError, binascii.Error, OverflowError):
        raise Denied('Invalid or expired action token') from None


def phone_context(event_user_id):
    """Adapt original HA event context user_id, never event data.

    Caller must establish provenance from the actual HA event, not an argument
    supplied to a public shell command. Missing identity fails closed.
    """
    if not isinstance(event_user_id, str) or not re.fullmatch(r'[0-9a-f]{32}', event_user_id):
        raise Denied('Missing or invalid HA user identity')
    return Context(event_user_id, 'phone')
