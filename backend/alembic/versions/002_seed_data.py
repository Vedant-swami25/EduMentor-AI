"""Seed data for boards, states, classes, and core subjects

Revision ID: 002_seed_data
Revises: 001_initial_schema
Create Date: 2024-01-01 00:00:01.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "002_seed_data"
down_revision: Union[str, None] = "001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Indian states and union territories
INDIAN_STATES = [
    ("AN", "Andaman and Nicobar Islands"),
    ("AP", "Andhra Pradesh"),
    ("AR", "Arunachal Pradesh"),
    ("AS", "Assam"),
    ("BR", "Bihar"),
    ("CH", "Chandigarh"),
    ("CT", "Chhattisgarh"),
    ("DN", "Dadra and Nagar Haveli and Daman and Diu"),
    ("DL", "Delhi"),
    ("GA", "Goa"),
    ("GJ", "Gujarat"),
    ("HR", "Haryana"),
    ("HP", "Himachal Pradesh"),
    ("JK", "Jammu and Kashmir"),
    ("JH", "Jharkhand"),
    ("KA", "Karnataka"),
    ("KL", "Kerala"),
    ("LA", "Ladakh"),
    ("LD", "Lakshadweep"),
    ("MP", "Madhya Pradesh"),
    ("MH", "Maharashtra"),
    ("MN", "Manipur"),
    ("ML", "Meghalaya"),
    ("MZ", "Mizoram"),
    ("NL", "Nagaland"),
    ("OD", "Odisha"),
    ("PY", "Puducherry"),
    ("PB", "Punjab"),
    ("RJ", "Rajasthan"),
    ("SK", "Sikkim"),
    ("TN", "Tamil Nadu"),
    ("TG", "Telangana"),
    ("TR", "Tripura"),
    ("UP", "Uttar Pradesh"),
    ("UK", "Uttarakhand"),
    ("WB", "West Bengal"),
]

# Core subjects for each class
CORE_SUBJECTS = {
    1: [
        ("MATH", "Mathematics", "core"),
        ("EVS", "Environmental Studies", "core"),
        ("ENG", "English", "language"),
        ("HIN", "Hindi", "language"),
    ],
    2: [
        ("MATH", "Mathematics", "core"),
        ("EVS", "Environmental Studies", "core"),
        ("ENG", "English", "language"),
        ("HIN", "Hindi", "language"),
    ],
    3: [
        ("MATH", "Mathematics", "core"),
        ("EVS", "Environmental Studies", "core"),
        ("ENG", "English", "language"),
        ("HIN", "Hindi", "language"),
    ],
    4: [
        ("MATH", "Mathematics", "core"),
        ("EVS", "Environmental Studies", "core"),
        ("ENG", "English", "language"),
        ("HIN", "Hindi", "language"),
    ],
    5: [
        ("MATH", "Mathematics", "core"),
        ("EVS", "Environmental Studies", "core"),
        ("ENG", "English", "language"),
        ("HIN", "Hindi", "language"),
    ],
    6: [
        ("MATH", "Mathematics", "core"),
        ("SCI", "Science", "core"),
        ("SST", "Social Studies", "core"),
        ("ENG", "English", "language"),
        ("HIN", "Hindi", "language"),
        ("SAN", "Sanskrit", "language"),
    ],
    7: [
        ("MATH", "Mathematics", "core"),
        ("SCI", "Science", "core"),
        ("SST", "Social Studies", "core"),
        ("ENG", "English", "language"),
        ("HIN", "Hindi", "language"),
        ("SAN", "Sanskrit", "language"),
    ],
    8: [
        ("MATH", "Mathematics", "core"),
        ("SCI", "Science", "core"),
        ("SST", "Social Studies", "core"),
        ("ENG", "English", "language"),
        ("HIN", "Hindi", "language"),
        ("SAN", "Sanskrit", "language"),
    ],
    9: [
        ("MATH", "Mathematics", "core"),
        ("SCI", "Science", "core"),
        ("SST", "Social Studies", "core"),
        ("ENG", "English", "language"),
        ("HIN", "Hindi", "language"),
        ("SAN", "Sanskrit", "language"),
    ],
    10: [
        ("MATH", "Mathematics", "core"),
        ("SCI", "Science", "core"),
        ("SST", "Social Studies", "core"),
        ("ENG", "English", "language"),
        ("HIN", "Hindi", "language"),
        ("SAN", "Sanskrit", "language"),
    ],
    11: [
        ("MATH", "Mathematics", "core"),
        ("PHY", "Physics", "core"),
        ("CHE", "Chemistry", "core"),
        ("BIO", "Biology", "core"),
        ("ENG", "English", "language"),
        ("HIN", "Hindi", "language"),
        ("CS", "Computer Science", "elective"),
        ("ECO", "Economics", "elective"),
        ("ACC", "Accountancy", "elective"),
        ("BST", "Business Studies", "elective"),
    ],
    12: [
        ("MATH", "Mathematics", "core"),
        ("PHY", "Physics", "core"),
        ("CHE", "Chemistry", "core"),
        ("BIO", "Biology", "core"),
        ("ENG", "English", "language"),
        ("HIN", "Hindi", "language"),
        ("CS", "Computer Science", "elective"),
        ("ECO", "Economics", "elective"),
        ("ACC", "Accountancy", "elective"),
        ("BST", "Business Studies", "elective"),
    ],
}


def upgrade() -> None:
    # Insert boards
    op.execute("""
        INSERT INTO boards (code, name, description) VALUES
        ('CBSE', 'CBSE', 'Central Board of Secondary Education'),
        ('ICSE', 'ICSE', 'Indian Certificate of Secondary Education'),
        ('STATE_BOARD', 'State Board', 'State-level education board'),
        ('OTHER', 'Other', 'Other board or curriculum')
        ON CONFLICT (code) DO NOTHING;
    """)

    # Batch-insert states for STATE_BOARD (single round-trip)
    state_values = ", ".join(
        f"('{code}', '{name}', 'STATE_BOARD')" for code, name in INDIAN_STATES
    )
    op.execute(
        f"INSERT INTO states (code, name, board_code) VALUES {state_values} ON CONFLICT (code) DO NOTHING;"
    )

    # Batch-insert classes 1-12 for each board (single round-trip)
    class_values = ", ".join(
        f"({level}, '{board_code}')"
        for board_code in ("CBSE", "ICSE", "STATE_BOARD")
        for level in range(1, 13)
    )
    op.execute(
        f"INSERT INTO classes (level, board_code) VALUES {class_values} ON CONFLICT (level, board_code) DO NOTHING;"
    )

    # Batch-insert core subjects for CBSE, ICSE, and STATE_BOARD (single round-trip)
    subj_values: list[str] = []
    for level, subjects in CORE_SUBJECTS.items():
        for code, name, category in subjects:
            subj_values.append(
                f"('{code}_{level}', '{name}', '{category}', "
                f"(SELECT id FROM classes WHERE level = {level} AND board_code = 'CBSE'))"
            )
    for level in range(1, 11):
        for code, name, category in CORE_SUBJECTS.get(level, []):
            subj_values.append(
                f"('{code}_ICSE_{level}', '{name}', '{category}', "
                f"(SELECT id FROM classes WHERE level = {level} AND board_code = 'ICSE'))"
            )
    for level in range(1, 13):
        for code, name, category in CORE_SUBJECTS.get(level, []):
            subj_values.append(
                f"('{code}_MH_{level}', '{name}', '{category}', "
                f"(SELECT id FROM classes WHERE level = {level} AND board_code = 'STATE_BOARD'))"
            )
    op.execute(
        f"INSERT INTO subjects (code, name, category, class_id) VALUES {', '.join(subj_values)} ON CONFLICT (code) DO NOTHING;"
    )


def downgrade() -> None:
    # Delete seed data in reverse order
    op.execute("DELETE FROM subjects WHERE code LIKE '%_%';")
    op.execute("DELETE FROM classes WHERE level BETWEEN 1 AND 12;")
    op.execute("DELETE FROM states WHERE board_code = 'STATE_BOARD';")
    op.execute("DELETE FROM boards WHERE code IN ('CBSE', 'ICSE', 'STATE_BOARD', 'OTHER');")