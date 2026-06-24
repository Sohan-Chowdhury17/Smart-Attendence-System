"""
test_app.py - Integration and unit tests for the Smart Attendance System
"""
import os
import unittest
import tempfile
import shutil

# Override database path to use a temporary DB for testing
import config
db_fd, temp_db_path = tempfile.mkstemp(suffix=".db")
os.close(db_fd)
config.DATABASE_PATH = temp_db_path

from main import create_app
from database.db import init_db, query, execute


class SmartAttendTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Initialize schema in the temporary database
        init_db()

    @classmethod
    def tearDownClass(cls):
        # Cleanup temporary database
        if os.path.exists(temp_db_path):
            try:
                os.remove(temp_db_path)
            except OSError:
                pass

    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.client = self.app.test_client()

    def test_database_initialization(self):
        """Test that the database schema is correctly initialized."""
        tables = query("SELECT name FROM sqlite_master WHERE type='table'")
        table_names = [t["name"] for t in tables]
        self.assertIn("users", table_names)
        self.assertIn("students", table_names)
        self.assertIn("subjects", table_names)
        self.assertIn("sessions", table_names)
        self.assertIn("attendance", table_names)

    def test_root_redirect(self):
        """Test that the root URL redirects to login when not authenticated."""
        response = self.client.get('/', follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertIn('/auth/login', response.headers['Location'])

    def test_login_page_renders(self):
        """Test that the login page renders successfully."""
        response = self.client.get('/auth/login')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Login', response.data)
        self.assertIn(b'email', response.data)
        self.assertIn(b'password', response.data)

    def test_invalid_login(self):
        """Test that logging in with invalid credentials fails."""
        response = self.client.post('/auth/login', data={
            'email': 'nonexistent@college.edu',
            'password': 'wrongpassword'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Invalid email or password', response.data)


if __name__ == '__main__':
    unittest.main()
