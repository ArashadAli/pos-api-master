from flask_testing import TestCase
from manager import app, db
from src import configs


class TestSetup(TestCase):

    def create_app(self):
        return app

    def setUp(self):
        config = configs.get('testing')
        app.config.from_object(config)
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()

    def test_setup(self):
        self.assertTrue(self.app is not None)
        self.assertTrue(self.client is not None)
        self.assertTrue(self._ctx is not None)
