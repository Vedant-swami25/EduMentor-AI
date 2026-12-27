"""Idempotent sample curriculum seeder for EduMentorAI Phase 1.

NOTE: All curriculum entries seeded here are clearly marked `is_sample=True`
and are provided as structured SAMPLE DATA for development and navigation.
They do NOT represent a complete verified official syllabus.

Usage:
    cd backend
    python -m app.db.seed
"""
import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Board,
    BoardType,
    Chapter,
    ClassLevel,
    Concept,
    ConceptPrerequisite,
    State,
    Subject,
    Topic,
)

# Configurable Indian States & Union Territories for State Board selection
INDIAN_STATES: list[tuple[str, str]] = [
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

# Dynamic sample subjects by board and class band
CBSE_SUBJECTS: dict[int, list[tuple[str, str, str]]] = {
    **{
        lvl: [
            ("MATH", "Mathematics", "Core"),
            ("EVS", "Environmental Studies", "Core"),
            ("ENG", "English", "Language"),
            ("HIN", "Hindi", "Language"),
        ]
        for lvl in range(1, 6)
    },
    **{
        lvl: [
            ("MATH", "Mathematics", "Core"),
            ("SCI", "Science", "Core"),
            ("SST", "Social Science", "Core"),
            ("ENG", "English", "Language"),
            ("HIN", "Hindi", "Language"),
            ("SAN", "Sanskrit", "Language"),
        ]
        for lvl in range(6, 9)
    },
    **{
        lvl: [
            ("MATH", "Mathematics", "Core"),
            ("SCI", "Science", "Core"),
            ("SST", "Social Science", "Core"),
            ("ENG", "English", "Language"),
            ("HIN", "Hindi", "Language"),
            ("IT", "Information Technology", "Elective"),
        ]
        for lvl in range(9, 11)
    },
    **{
        lvl: [
            ("MATH", "Mathematics", "Science"),
            ("PHY", "Physics", "Science"),
            ("CHE", "Chemistry", "Science"),
            ("BIO", "Biology", "Science"),
            ("CS", "Computer Science", "Elective"),
            ("ENG", "English", "Language"),
            ("ECO", "Economics", "Commerce"),
            ("ACC", "Accountancy", "Commerce"),
            ("BST", "Business Studies", "Commerce"),
            ("HIS", "History", "Humanities"),
        ]
        for lvl in range(11, 13)
    },
}

ICSE_SUBJECTS: dict[int, list[tuple[str, str, str]]] = {
    **{
        lvl: [
            ("MATH", "Mathematics", "Core"),
            ("EVS", "Environmental Studies", "Core"),
            ("ENGL", "English Language", "Language"),
            ("ENGI", "English Literature", "Language"),
            ("HIN", "Hindi", "Language"),
        ]
        for lvl in range(1, 6)
    },
    **{
        lvl: [
            ("MATH", "Mathematics", "Core"),
            ("PHY", "Physics", "Science"),
            ("CHE", "Chemistry", "Science"),
            ("BIO", "Biology", "Science"),
            ("HISC", "History & Civics", "Social Studies"),
            ("GEO", "Geography", "Social Studies"),
            ("ENGL", "English Language", "Language"),
            ("ENGI", "English Literature", "Language"),
            ("HIN", "Hindi", "Language"),
            ("COMP", "Computer Applications", "Elective"),
        ]
        for lvl in range(6, 11)
    },
    **{
        lvl: [
            ("ENGL", "English Language", "Language"),
            ("ENGI", "English Literature", "Language"),
            ("MATH", "Mathematics", "Science"),
            ("PHY", "Physics", "Science"),
            ("CHE", "Chemistry", "Science"),
            ("BIO", "Biology", "Science"),
            ("CS", "Computer Science", "Elective"),
            ("ECO", "Economics", "Commerce"),
            ("COMM", "Commerce", "Commerce"),
            ("ACC", "Accounts", "Commerce"),
        ]
        for lvl in range(11, 13)
    },
}

# State-specific regional language mapping (extensible for more states)
STATE_LANGUAGE_MAP: dict[str, tuple[str, str]] = {
    "MH": ("MAR", "Marathi"),
    "KA": ("KAN", "Kannada"),
    "TN": ("TAM", "Tamil"),
    "KL": ("MAL", "Malayalam"),
    "AP": ("TEL", "Telugu"),
    "TG": ("TEL", "Telugu"),
    "GJ": ("GUJ", "Gujarati"),
    "WB": ("BEN", "Bengali"),
    "PB": ("PAN", "Punjabi"),
    "OD": ("ORI", "Odia"),
    "AS": ("ASM", "Assamese"),
}

# Default subjects for states that don't yet have custom subject sets
STATE_DEFAULT_SUBJECTS: dict[int, list[tuple[str, str, str]]] = {
    **{
        lvl: [
            ("MATH", "Mathematics", "Core"),
            ("EVS", "Environmental Studies", "Core"),
            ("ENG", "English", "Language"),
        ]
        for lvl in range(1, 6)
    },
    **{
        lvl: [
            ("MATH", "Mathematics", "Core"),
            ("SCI", "Science", "Core"),
            ("SST", "Social Studies", "Core"),
            ("ENG", "English", "Language"),
        ]
        for lvl in range(6, 11)
    },
    **{
        lvl: [
            ("MATH", "Mathematics", "Science"),
            ("PHY", "Physics", "Science"),
            ("CHE", "Chemistry", "Science"),
            ("BIO", "Biology", "Science"),
            ("ENG", "English", "Language"),
            ("ECO", "Economics", "Commerce"),
        ]
        for lvl in range(11, 13)
    },
}

# Clearly labeled SAMPLE curriculum hierarchy (Chapter -> Topic -> Concept)
SAMPLE_HIERARCHY: dict[str, list[dict]] = {
    "CBSE_10_SCI": [
        {
            "code": "BIO_LIFE_PROC",
            "name": "Life Processes (Sample)",
            "description": "Sample biology chapter covering essential life functions in living organisms.",
            "topics": [
                {
                    "code": "NUTRITION",
                    "name": "Nutrition",
                    "description": "Autotrophic and heterotrophic modes of nutrition.",
                    "concepts": [
                        ("PHOTOSYNTHESIS", "Photosynthesis", "Process by which green plants convert light energy into chemical energy."),
                        ("AUTOTROPHIC", "Autotrophic Nutrition", "Organisms synthesizing their own food using inorganic materials."),
                        ("HETEROTROPHIC", "Heterotrophic Nutrition", "Organisms obtaining food from other organic sources."),
                    ],
                },
                {
                    "code": "RESPIRATION",
                    "name": "Respiration",
                    "description": "Breakdown of food to release cellular energy.",
                    "concepts": [
                        ("AEROBIC_RESP", "Aerobic Respiration", "Respiration occurring in the presence of oxygen."),
                        ("ANAEROBIC_RESP", "Anaerobic Respiration", "Respiration occurring in the absence of oxygen."),
                    ],
                },
            ],
        },
        {
            "code": "PHY_LIGHT",
            "name": "Light — Reflection and Refraction (Sample)",
            "description": "Sample physics chapter introducing mirrors, lenses, and laws of reflection.",
            "topics": [
                {
                    "code": "REFLECTION",
                    "name": "Reflection of Light",
                    "description": "Laws of reflection and spherical mirrors.",
                    "concepts": [
                        ("LAWS_OF_REFLECTION", "Laws of Reflection", "Angle of incidence equals angle of reflection."),
                        ("CONCAVE_MIRROR", "Concave Mirror", "Converging spherical mirror reflecting surface curved inward."),
                    ],
                }
            ],
        },
    ],
    "CBSE_10_MATH": [
        {
            "code": "QUADRATIC_EQ",
            "name": "Quadratic Equations (Sample)",
            "description": "Sample mathematics chapter covering degree-2 polynomial equations.",
            "topics": [
                {
                    "code": "STD_FORM",
                    "name": "Standard Form and Roots",
                    "description": "Understanding ax² + bx + c = 0 and factorization.",
                    "concepts": [
                        ("FACTORIZATION", "Factorization Method", "Finding roots by splitting the middle term."),
                        ("QUADRATIC_FORMULA", "Quadratic Formula", "General formula for computing roots using the discriminant."),
                    ],
                }
            ],
        },
    ],
    "ICSE_10_BIO": [
        {
            "code": "PLANT_PHYS",
            "name": "Plant Physiology (Sample)",
            "description": "Sample ICSE Biology chapter on absorption and photosynthesis.",
            "topics": [
                {
                    "code": "ICSE_PHOTOSYNTH",
                    "name": "Photosynthesis Overview",
                    "description": "Chloroplast structure and light/dark reactions.",
                    "concepts": [
                        ("CHLOROPLAST", "Chloroplast Structure", "Site of photosynthesis containing chlorophyll."),
                        ("STOMATA", "Stomata & Gas Exchange", "Tiny pores regulating CO₂ intake and transpiration."),
                    ],
                }
            ],
        }
    ],
    "SB_MH_10_SCI": [
        {
            "code": "MH_GRAVITATION",
            "name": "Gravitation (Sample)",
            "description": "Sample Maharashtra State Board Science chapter.",
            "topics": [
                {
                    "code": "KEPLER_LAWS",
                    "name": "Kepler's Laws & Gravity",
                    "description": "Planetary motion and universal law of gravitation.",
                    "concepts": [
                        ("NEWTON_GRAV", "Universal Law of Gravitation", "Mutual attraction proportional to product of masses."),
                    ],
                }
            ],
        }
    ],
}


async def _get_or_create_class(
    session: AsyncSession, level: int, board_code: BoardType
) -> ClassLevel:
    result = await session.execute(
        select(ClassLevel).where(
            ClassLevel.level == level,
            ClassLevel.board_code == board_code,
        )
    )
    obj = result.scalar_one_or_none()
    if obj is None:
        obj = ClassLevel(level=level, board_code=board_code)
        session.add(obj)
        await session.flush()
    return obj


async def _upsert_subject(
    session: AsyncSession,
    code: str,
    name: str,
    category: str,
    class_id,
    state_code: str | None = None,
) -> Subject:
    result = await session.execute(select(Subject).where(Subject.code == code))
    obj = result.scalar_one_or_none()
    if obj is None:
        obj = Subject(
            code=code,
            name=name,
            category=category,
            class_id=class_id,
            state_code=state_code,
            is_sample=True,
        )
        session.add(obj)
        await session.flush()
    return obj


async def seed_curriculum(session: AsyncSession) -> dict[str, int]:
    """Idempotently seed boards, states, classes, subjects, and sample hierarchy."""
    # 1. Boards (always ICSE, never CISCE)
    board_defs = [
        (BoardType.CBSE, "CBSE", "Central Board of Secondary Education"),
        (BoardType.ICSE, "ICSE", "Indian Certificate of Secondary Education"),
        (BoardType.STATE_BOARD, "State Board", "State-level education board"),
        (BoardType.OTHER, "Other", "Other educational background or custom curriculum"),
    ]
    for code, name, desc in board_defs:
        existing = await session.get(Board, code)
        if existing is None:
            session.add(Board(code=code, name=name, description=desc))
    await session.flush()

    # 2. States for STATE_BOARD
    for code, name in INDIAN_STATES:
        existing_state = await session.get(State, code)
        if existing_state is None:
            session.add(State(code=code, name=name, board_code=BoardType.STATE_BOARD))
    await session.flush()

    # 3. Classes 1–12 and Subjects for CBSE, ICSE, STATE_BOARD
    subject_count = 0
    for level in range(1, 13):
        cbse_cls = await _get_or_create_class(session, level, BoardType.CBSE)
        for s_code, s_name, s_cat in CBSE_SUBJECTS[level]:
            await _upsert_subject(session, f"CBSE_{level}_{s_code}", s_name, s_cat, cbse_cls.id)
            subject_count += 1

        icse_cls = await _get_or_create_class(session, level, BoardType.ICSE)
        for s_code, s_name, s_cat in ICSE_SUBJECTS[level]:
            await _upsert_subject(session, f"ICSE_{level}_{s_code}", s_name, s_cat, icse_cls.id)
            subject_count += 1

        sb_cls = await _get_or_create_class(session, level, BoardType.STATE_BOARD)
        # Seed generic default State Board subjects (state_code=None) as fallback
        for s_code, s_name, s_cat in STATE_DEFAULT_SUBJECTS[level]:
            await _upsert_subject(
                session, f"SB_GEN_{level}_{s_code}", s_name, s_cat, sb_cls.id, state_code=None
            )
            subject_count += 1

        # Seed state-specific subject sets for key configured states
        for state_code, (lang_code, lang_name) in STATE_LANGUAGE_MAP.items():
            for s_code, s_name, s_cat in STATE_DEFAULT_SUBJECTS[level]:
                await _upsert_subject(
                    session,
                    f"SB_{state_code}_{level}_{s_code}",
                    s_name,
                    s_cat,
                    sb_cls.id,
                    state_code=state_code,
                )
                subject_count += 1
            await _upsert_subject(
                session,
                f"SB_{state_code}_{level}_{lang_code}",
                lang_name,
                "Language",
                sb_cls.id,
                state_code=state_code,
            )
            subject_count += 1

    # 4. Sample chapters, topics, concepts & a sample prerequisite edge
    chapter_count = 0
    topic_count = 0
    concept_count = 0
    concept_map: dict[str, Concept] = {}

    for subject_code, chapters in SAMPLE_HIERARCHY.items():
        subject = await session.get(Subject, subject_code)
        if subject is None:
            continue
        for ch_idx, ch_data in enumerate(chapters):
            ch_res = await session.execute(
                select(Chapter).where(
                    Chapter.subject_code == subject_code,
                    Chapter.code == ch_data["code"],
                )
            )
            chapter = ch_res.scalar_one_or_none()
            if chapter is None:
                chapter = Chapter(
                    code=ch_data["code"],
                    name=ch_data["name"],
                    description=ch_data.get("description"),
                    subject_code=subject_code,
                    order_idx=ch_idx,
                    is_sample=True,
                )
                session.add(chapter)
                await session.flush()
            chapter_count += 1

            for tp_idx, tp_data in enumerate(ch_data["topics"]):
                tp_res = await session.execute(
                    select(Topic).where(
                        Topic.chapter_id == chapter.id,
                        Topic.code == tp_data["code"],
                    )
                )
                topic = tp_res.scalar_one_or_none()
                if topic is None:
                    topic = Topic(
                        code=tp_data["code"],
                        name=tp_data["name"],
                        description=tp_data.get("description"),
                        chapter_id=chapter.id,
                        order_idx=tp_idx,
                        is_sample=True,
                    )
                    session.add(topic)
                    await session.flush()
                topic_count += 1

                for c_idx, (c_code, c_name, c_desc) in enumerate(tp_data["concepts"]):
                    c_res = await session.execute(
                        select(Concept).where(
                            Concept.topic_id == topic.id,
                            Concept.code == c_code,
                        )
                    )
                    concept = c_res.scalar_one_or_none()
                    if concept is None:
                        concept = Concept(
                            code=c_code,
                            name=c_name,
                            description=c_desc,
                            topic_id=topic.id,
                            order_idx=c_idx,
                            is_sample=True,
                        )
                        session.add(concept)
                        await session.flush()
                    concept_map[c_code] = concept
                    concept_count += 1

    # Add sample prerequisite: Photosynthesis requires Autotrophic Nutrition
    if "PHOTOSYNTHESIS" in concept_map and "AUTOTROPHIC" in concept_map:
        p_target = concept_map["PHOTOSYNTHESIS"].id
        p_req = concept_map["AUTOTROPHIC"].id
        existing_prereq = await session.execute(
            select(ConceptPrerequisite).where(
                ConceptPrerequisite.concept_id == p_target,
                ConceptPrerequisite.prerequisite_concept_id == p_req,
            )
        )
        if existing_prereq.scalar_one_or_none() is None:
            session.add(
                ConceptPrerequisite(
                    concept_id=p_target,
                    prerequisite_concept_id=p_req,
                )
            )

    await session.flush()
    return {
        "boards": len(board_defs),
        "states": len(INDIAN_STATES),
        "subjects": subject_count,
        "sample_chapters": chapter_count,
        "sample_topics": topic_count,
        "sample_concepts": concept_count,
    }


async def main() -> None:
    from app.db.connection import db

    db.connect()
    if not db.is_connected:
        raise SystemExit("DATABASE_URL is not configured. Set it in backend/.env before seeding.")
    try:
        async with db.session() as session:
            summary = await seed_curriculum(session)
            print("Sample curriculum seeded successfully:", summary)
    finally:
        await db.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
