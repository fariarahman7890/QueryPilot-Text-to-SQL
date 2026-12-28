import tempfile
import unittest
from pathlib import Path
from app.data import build_db
from app.query import plan, execute_readonly
class QueryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"test.db"
        build_db(self.path)
    def tearDown(self): self.temp.cleanup()
    def test_group_sum(self):
        regions=execute_readonly(self.path,plan("revenue by region"))
        total=execute_readonly(self.path,plan("total revenue"))
        self.assertAlmostEqual(sum(row[1] for row in regions["rows"]),total["rows"][0][0],places=2)
    def test_row_limit(self):
        self.assertTrue(execute_readonly(self.path,"SELECT * FROM sales",8)["truncated"])
    def test_unsafe_queries(self):
        for sql in ["DROP TABLE sales","SELECT * FROM sqlite_master","SELECT load_extension('x')","SELECT * FROM sales; DELETE FROM sales", "WITH x AS (SELECT 1) DELETE FROM sales"]:
            with self.subTest(sql=sql), self.assertRaises(ValueError): execute_readonly(self.path,sql)
    def test_unknown_question(self):
        with self.assertRaises(ValueError): plan("unrecognized intent")
    def test_api(self):
        from fastapi.testclient import TestClient
        from app import api
        old=api.DB
        try:
            api.DB=self.path
            with TestClient(api.app) as client:
                self.assertEqual(client.get("/health").status_code,200)
                self.assertEqual(client.post("/query",json={"question":"top products"}).status_code,200)
                self.assertEqual(client.post("/query",json={"question":"unknown request"}).status_code,400)
        finally: api.DB=old
