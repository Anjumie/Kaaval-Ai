import os
import unittest

os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.models.database import Entity, Message
from app.services.analysis import extract_case_entities


class AnalysisEntityTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        SQLModel.metadata.create_all(self.engine)
        self.case_id = "analysis-test-case"

        with Session(self.engine) as session:
            session.add_all([
                Message(
                    case_id=self.case_id,
                    source="whatsapp",
                    sender="Asha",
                    content=(
                        "Contact me at asha@example.org. "
                        "My number is +91 98765 43210. "
                        "Profile: @asha_123 "
                        "Website: https://example.com"
                    ),
                ),
                Message(
                    case_id=self.case_id,
                    source="whatsapp",
                    sender="Rohan",
                    content="See you tomorrow, Asha.",
                ),
            ])
            session.commit()

    def tearDown(self):
        self.engine.dispose()

    def test_extract_entities_and_repeat_without_duplicates(self):
        with Session(self.engine) as session:
            first_count = extract_case_entities(session, self.case_id)
            session.commit()

            first_entities = session.exec(
                select(Entity).where(Entity.case_id == self.case_id)
            ).all()

            self.assertEqual(first_count, 6)

            by_key = {
                (entity.entity_type, entity.normalized_value): entity
                for entity in first_entities
            }

            self.assertIn(("person", "asha"), by_key)
            self.assertIn(("person", "rohan"), by_key)
            self.assertIn(("email", "asha@example.org"), by_key)
            self.assertIn(("phone", "919876543210"), by_key)
            self.assertIn(("username", "@asha_123"), by_key)
            self.assertIn(("url", "https://example.com"), by_key)

            source_ids = {
                message.id
                for message in session.exec(
                    select(Message).where(Message.case_id == self.case_id)
                ).all()
            }

            for entity in first_entities:
                self.assertTrue(set(entity.source_message_ids).issubset(source_ids))

            second_count = extract_case_entities(session, self.case_id)
            session.commit()

            second_entities = session.exec(
                select(Entity).where(Entity.case_id == self.case_id)
            ).all()

            self.assertEqual(second_count, first_count)
            self.assertEqual(len(second_entities), len(first_entities))


if __name__ == "__main__":
    unittest.main()
