import base64
import pytest
from apps.api.app import totp

# RFC 6238 Appendix B SHA-1 test vectors (last 6 digits for this application).
@pytest.mark.parametrize('timestamp,expected', [(59,'287082'),(1111111109,'081804'),(1111111111,'050471'),(1234567890,'005924'),(2000000000,'279037'),(20000000000,'353130')])
def test_rfc6238(timestamp, expected):
    secret=base64.b32encode(b'12345678901234567890').decode()
    assert totp.primitive(secret).generate(timestamp).decode()==expected
    assert totp.match_step(secret, expected, timestamp)==timestamp//30


def test_window_and_uri():
    from urllib.parse import urlsplit, parse_qs
    secret=totp.new_secret(); timestamp=1234567890
    code=totp.primitive(secret).generate(timestamp).decode()
    assert totp.match_step(secret, code, timestamp+30)==timestamp//30
    assert totp.match_step(secret, code, timestamp+120) is None
    assert totp.match_step(secret,'abcdef',timestamp) is None
    uri=urlsplit(totp.provisioning_uri(secret,'analyst.test'))
    assert uri.scheme=='otpauth' and uri.netloc=='totp'
    assert parse_qs(uri.query)['secret']==[secret]
