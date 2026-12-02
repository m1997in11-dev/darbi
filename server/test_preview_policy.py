import importlib.util
import tempfile
import unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location('verify_preview',Path(__file__).resolve().parents[1]/'scripts/verify-preview-manifest.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
MANIFEST='<manifest xmlns:android="http://schemas.android.com/apk/res/android"><application android:networkSecurityConfig="@xml/darbi_network_security"/></manifest>'
POLICY='<network-security-config><base-config cleartextTrafficPermitted="false"/><domain-config cleartextTrafficPermitted="true"><domain includeSubdomains="false">127.0.0.1</domain><domain includeSubdomains="false">localhost</domain></domain-config></network-security-config>'
class PreviewPolicyTests(unittest.TestCase):
    def check(self,manifest=MANIFEST,policy=POLICY):
        with tempfile.TemporaryDirectory() as tmp:
            a=Path(tmp)/'manifest.xml';b=Path(tmp)/'policy.xml';a.write_text(manifest);b.write_text(policy);m.verify(a,b)
    def test_exact_loopback_allowed(self):self.check()
    def test_missing_include_subdomains_rejected(self):
        with self.assertRaises(ValueError):self.check(policy=POLICY.replace(' includeSubdomains="false"',''))
    def test_subdomains_rejected(self):
        with self.assertRaises(ValueError):self.check(policy=POLICY.replace('includeSubdomains="false"','includeSubdomains="true"'))
    def test_external_host_rejected(self):
        with self.assertRaises(ValueError):self.check(policy=POLICY.replace('localhost','example.com'))
    def test_cleartext_base_rejected(self):
        with self.assertRaises(ValueError):self.check(policy=POLICY.replace('"false"','"true"'))
    def test_manifest_cleartext_rejected(self):
        with self.assertRaises(ValueError):self.check(manifest=MANIFEST.replace('<application ','<application android:usesCleartextTraffic="true" '))
    def test_missing_policy_rejected(self):
        with self.assertRaises(ValueError):self.check(manifest=MANIFEST.replace('@xml/darbi_network_security','@xml/other'))
