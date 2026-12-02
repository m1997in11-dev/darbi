"""Reject missing or unrestricted preview cleartext policy before Android compilation."""
import sys
import xml.etree.ElementTree as ET
ANDROID = '{http://schemas.android.com/apk/res/android}'
def verify(manifest, policy):
    app = ET.parse(manifest).getroot().find('application')
    if app is None or app.get(ANDROID+'networkSecurityConfig') != '@xml/darbi_network_security':
        raise ValueError('Missing Darbi loopback network security configuration')
    if app.get(ANDROID+'usesCleartextTraffic') == 'true':
        raise ValueError('Unrestricted cleartext traffic')
    root = ET.parse(policy).getroot()
    if root.tag != 'network-security-config' or len(root) != 2:
        raise ValueError('Unexpected network policy')
    base, domain = root.find('base-config'), root.find('domain-config')
    if base is None or base.attrib != {'cleartextTrafficPermitted':'false'} or len(base):
        raise ValueError('Base policy must reject cleartext')
    if domain is None or domain.attrib != {'cleartextTrafficPermitted':'true'}:
        raise ValueError('Loopback exception missing')
    if len(domain) != 2 or any(d.tag != 'domain' or d.attrib != {'includeSubdomains':'false'} or len(d) for d in domain) or {d.text for d in domain} != {'127.0.0.1','localhost'}:
        raise ValueError('Only exact loopback hosts may use HTTP')
if __name__ == '__main__':
    verify(*sys.argv[1:]); print('Loopback-only policy verified.')
