import tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
import app as module
class APITests(unittest.TestCase):
    def test_workspace_and_workflow(self):
        with tempfile.TemporaryDirectory() as tmp:
            previous=module.DB;module.DB=Path(tmp)/'test.db'
            try:
                a=TestClient(module.app);b=TestClient(module.app)
                self.assertEqual(a.get('/').status_code,200)
                self.assertIsNone(a.get('/api/state').json()['result'])
                post=lambda action,**kw:a.post('/api/action',json={'month':'2026-12','action':action,**kw})
                generated=post('generate');self.assertEqual(generated.status_code,200)
                self.assertEqual(generated.json()['result']['mandatory'],42)
                self.assertEqual(post('publish').status_code,400)
                self.assertEqual(post('event',employee='E01',date='2026-12-07',status='L').json()['result']['mandatory'],44)
                self.assertIn('Employee,Pod',a.get('/api/export').text)
                self.assertIsNone(b.get('/api/state').json()['result'])
                self.assertEqual(post('rule',brand='bad',process='CS',block='AM',policy='365',minimum=1).status_code,400)
                self.assertEqual(post('reset').status_code,200)
                self.assertIsNone(a.get('/api/state').json()['result'])
            finally:module.DB=previous
