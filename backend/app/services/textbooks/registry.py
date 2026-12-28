"""Official textbook source registry & verified metadata seed definitions.

Strict Honesty & Copyright Rules:
- Only sources whose official domain/terms were checked are marked ``verified``.
- Additional Indian State Board portals are registered as ``registry_only``
  so students and admins see honestly what is integrated vs planned.
- Board display name for CISCE examinations is ALWAYS ``ICSE`` (never ``CISCE``).
- NO NCERT PDFs, NO private-publisher ICSE PDFs, and NO Balbharati PDFs are
  rehosted, proxied, or marked freely redistributable.
"""
from __future__ import annotations

from typing import Any

# ─── Verified & Extensible Official Sources ───────────────────────────────

OFFICIAL_SOURCES: list[dict[str, Any]] = [
    # CBSE / NCERT (verified official portals)
    {
        "code": "ncert",
        "board_code": "CBSE",
        "state_code": None,
        "name": "NCERT Official Textbooks Portal",
        "official_url": "https://ncert.nic.in/textbook.php",
        "catalog_url": "https://ncert.nic.in/textbook.php",
        "integration_status": "verified",
        "copyright_summary": (
            "Copyright © NCERT (Indian Copyright Act, 1957). Students may download "
            "individual chapters/books directly from NCERT for personal educational use. "
            "Rehosting, redistribution, commercial sale, or removal of watermarks is prohibited "
            "without prior written permission from NCERT Publication Division."
        ),
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "ncert_books",
        "board_code": "CBSE",
        "state_code": None,
        "name": "NCERT Books Portal",
        "official_url": "https://ncertbooks.ncert.gov.in/",
        "catalog_url": "https://ncertbooks.ncert.gov.in/",
        "integration_status": "verified",
        "copyright_summary": (
            "Copyright © NCERT. Portal redirects to login and sets X-Frame-Options: SAMEORIGIN; "
            "linked externally only. No redistribution or embedding."
        ),
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "epathshala",
        "board_code": "CBSE",
        "state_code": None,
        "name": "ePathshala (NCERT / Ministry of Education)",
        "official_url": "https://epathshala.nic.in/",
        "catalog_url": "https://epathshala.nic.in/",
        "integration_status": "verified",
        "copyright_summary": (
            "Official NCERT digital textbook platform. Same NCERT copyright restrictions apply; "
            "personal study access only via official portal."
        ),
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "diksha",
        "board_code": "CBSE",
        "state_code": None,
        "name": "DIKSHA — Digital Infrastructure for Knowledge Sharing",
        "official_url": "https://diksha.gov.in/",
        "catalog_url": "https://diksha.gov.in/",
        "integration_status": "verified",
        "copyright_summary": (
            "Official Government of India digital learning portal. Sets X-Frame-Options: SAMEORIGIN; "
            "opened externally via official link."
        ),
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": True,
    },
    # ICSE (official CISCE portal — board code/name displayed as ICSE)
    {
        "code": "cisce_publications",
        "board_code": "ICSE",
        "state_code": None,
        "name": "ICSE Official Syllabus & Publications (cisce.org)",
        "official_url": "https://cisce.org/",
        "catalog_url": "https://cisce.org/regulations-and-syllabuses-icse/",
        "integration_status": "verified",
        "copyright_summary": (
            "Official syllabus and prescribed reading information published on cisce.org. "
            "Private-publisher textbooks are copyrighted and must be purchased or accessed "
            "through legitimate publishers. Automated scraping/embedding is blocked (HTTP 403 / SAMEORIGIN)."
        ),
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    # Maharashtra State Board / Balbharati (verified live HTTP 200)
    {
        "code": "maharashtra_balbharati",
        "board_code": "STATE_BOARD",
        "state_code": "MH",
        "name": "Balbharati (Maharashtra State Bureau of Textbook Production)",
        "official_url": "https://ebalbharati.in/",
        "catalog_url": "https://ebooks.ebalbharati.in/",
        "integration_status": "verified",
        "copyright_summary": (
            "Copyright © Balbharati, Pune. Free PDF downloads are provided directly on "
            "ebalbharati.in for personal educational study. Commercial/app redistribution or "
            "supplementary publishing requires a formal Balbharati Copyright License."
        ),
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": True,
    },
    {
        "code": "maharashtra_balbharati_archives",
        "board_code": "STATE_BOARD",
        "state_code": "MH",
        "name": "Balbharati Textbook Archives",
        "official_url": "https://books.ebalbharati.in/archives/",
        "catalog_url": "https://books.ebalbharati.in/archives/",
        "integration_status": "verified",
        "copyright_summary": (
            "Official Balbharati archive portal for previous/current syllabus PDFs. "
            "Personal use only via official link; no unauthorized third-party redistribution."
        ),
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": True,
    },
    # ─── Extensible State Board Source Registry (NOT yet catalogued) ────────
    {
        "code": "gujarat_gsbstb",
        "board_code": "STATE_BOARD",
        "state_code": "GJ",
        "name": "Gujarat State School Textbook Board (GSBSTB)",
        "official_url": "https://gsbstb.org/",
        "catalog_url": None,
        "integration_status": "registry_only",
        "copyright_summary": "Official state portal registered. Catalogue not yet integrated or verified.",
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "rajasthan_rbse",
        "board_code": "STATE_BOARD",
        "state_code": "RJ",
        "name": "Rajasthan State Textbook Board / RSCERT",
        "official_url": "https://rajeduboard.rajasthan.gov.in/",
        "catalog_url": None,
        "integration_status": "registry_only",
        "copyright_summary": "Official state portal registered. Catalogue not yet integrated or verified.",
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "up_upmsp",
        "board_code": "STATE_BOARD",
        "state_code": "UP",
        "name": "Uttar Pradesh Madhyamik Shiksha Parishad (UPMSP)",
        "official_url": "https://upmsp.edu.in/",
        "catalog_url": None,
        "integration_status": "registry_only",
        "copyright_summary": "Official state portal registered. Catalogue not yet integrated or verified.",
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "mp_mpbse",
        "board_code": "STATE_BOARD",
        "state_code": "MP",
        "name": "Madhya Pradesh Textbook Corporation / MPBSE",
        "official_url": "https://mpbse.nic.in/",
        "catalog_url": None,
        "integration_status": "registry_only",
        "copyright_summary": "Official state portal registered. Catalogue not yet integrated or verified.",
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "karnataka_ktbs",
        "board_code": "STATE_BOARD",
        "state_code": "KA",
        "name": "Karnataka Textbook Society (KTBS)",
        "official_url": "https://ktbs.karnataka.gov.in/",
        "catalog_url": None,
        "integration_status": "registry_only",
        "copyright_summary": "Official state portal registered. Catalogue not yet integrated or verified.",
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "tamil_nadu_tntb",
        "board_code": "STATE_BOARD",
        "state_code": "TN",
        "name": "Tamil Nadu Textbook and Educational Services Corporation",
        "official_url": "https://textbookcorp.tn.gov.in/",
        "catalog_url": None,
        "integration_status": "registry_only",
        "copyright_summary": "Official state portal registered. Catalogue not yet integrated or verified.",
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "kerala_scert",
        "board_code": "STATE_BOARD",
        "state_code": "KL",
        "name": "SCERT Kerala (Samagra)",
        "official_url": "https://scert.kerala.gov.in/",
        "catalog_url": None,
        "integration_status": "registry_only",
        "copyright_summary": "Official state portal registered. Catalogue not yet integrated or verified.",
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "west_bengal_wbbse",
        "board_code": "STATE_BOARD",
        "state_code": "WB",
        "name": "West Bengal Board of Secondary Education (WBBSE)",
        "official_url": "https://wbbse.wb.gov.in/",
        "catalog_url": None,
        "integration_status": "registry_only",
        "copyright_summary": "Official state portal registered. Catalogue not yet integrated or verified.",
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "telangana_scert",
        "board_code": "STATE_BOARD",
        "state_code": "TS",
        "name": "SCERT Telangana",
        "official_url": "https://scert.telangana.gov.in/",
        "catalog_url": None,
        "integration_status": "registry_only",
        "copyright_summary": "Official state portal registered. Catalogue not yet integrated or verified.",
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "andhra_pradesh_scert",
        "board_code": "STATE_BOARD",
        "state_code": "AP",
        "name": "AP SCERT (Andhra Pradesh)",
        "official_url": "https://cse.ap.gov.in/",
        "catalog_url": None,
        "integration_status": "registry_only",
        "copyright_summary": "Official state portal registered. Catalogue not yet integrated or verified.",
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "punjab_pseb",
        "board_code": "STATE_BOARD",
        "state_code": "PB",
        "name": "Punjab School Education Board (PSEB)",
        "official_url": "https://www.pseb.ac.in/",
        "catalog_url": None,
        "integration_status": "registry_only",
        "copyright_summary": "Official state portal registered. Catalogue not yet integrated or verified.",
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "haryana_hbse",
        "board_code": "STATE_BOARD",
        "state_code": "HR",
        "name": "Board of School Education Haryana / SCERT Haryana",
        "official_url": "https://scertharyana.gov.in/",
        "catalog_url": None,
        "integration_status": "registry_only",
        "copyright_summary": "Official state portal registered. Catalogue not yet integrated or verified.",
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "bihar_bstbpc",
        "board_code": "STATE_BOARD",
        "state_code": "BR",
        "name": "Bihar State Textbook Publishing Corporation (BSTBPC)",
        "official_url": "https://bstbpc.gov.in/",
        "catalog_url": None,
        "integration_status": "registry_only",
        "copyright_summary": "Official state portal registered. Catalogue not yet integrated or verified.",
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "assam_scert",
        "board_code": "STATE_BOARD",
        "state_code": "AS",
        "name": "SCERT Assam / ASTPPC",
        "official_url": "https://scert.assam.gov.in/",
        "catalog_url": None,
        "integration_status": "registry_only",
        "copyright_summary": "Official state portal registered. Catalogue not yet integrated or verified.",
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
    {
        "code": "odisha_osepa",
        "board_code": "STATE_BOARD",
        "state_code": "OD",
        "name": "Odisha Text Book Bureau / OSEPA",
        "official_url": "https://osepa.odisha.gov.in/",
        "catalog_url": None,
        "integration_status": "registry_only",
        "copyright_summary": "Official state portal registered. Catalogue not yet integrated or verified.",
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "automated_sync_allowed": False,
    },
]


# ─── Curated Official-Link Textbook Catalogue Entries ────────────────────
# Only links directly to verified official portals (NO rehosted/pirated PDFs).
# ``chapters`` lists high-level placeholder/overview items ONLY where clearly
# marked ``is_sample=True``; otherwise empty until verified from official TOC.

def _ncert_entry(
    key: str,
    class_level: int,
    subject_name: str,
    title: str,
    medium: str = "English",
    year: str = "2024–25",
    chapters: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "source_code": "ncert",
        "external_key": key,
        "board_code": "CBSE",
        "state_code": None,
        "class_level": class_level,
        "subject_code": f"CBSE_{class_level}_{subject_name[:4].upper().replace(' ', '')}",
        "subject_name": subject_name,
        "medium": medium,
        "title": title,
        "edition": "Rationalised Edition",
        "syllabus_year": year,
        "publisher": "NCERT (National Council of Educational Research and Training)",
        "source_name": "NCERT Official Textbooks Portal",
        "official_source_url": "https://ncert.nic.in/textbook.php",
        "document_url": "https://ncert.nic.in/textbook.php",
        "access_type": "official_external_link",
        "copyright_status": "Copyright © NCERT — personal study via official portal only (no rehosting)",
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "download_allowed": False,
        "chapter_count": len(chapters) if chapters else None,
        "availability_status": "link_verified",
        "chapters": chapters or [],
    }


def _mh_entry(
    key: str,
    class_level: int,
    subject_name: str,
    title: str,
    medium: str = "English",
    year: str = "2024–25",
    url: str = "https://ebooks.ebalbharati.in/",
) -> dict[str, Any]:
    return {
        "source_code": "maharashtra_balbharati",
        "external_key": key,
        "board_code": "STATE_BOARD",
        "state_code": "MH",
        "class_level": class_level,
        "subject_code": f"SB_MH_{class_level}_{subject_name[:4].upper().replace(' ', '')}",
        "subject_name": subject_name,
        "medium": medium,
        "title": title,
        "edition": "State Syllabus",
        "syllabus_year": year,
        "publisher": "Balbharati, Pune",
        "source_name": "Balbharati eBooks Portal",
        "official_source_url": "https://ebooks.ebalbharati.in/",
        "document_url": url,
        "access_type": "official_external_link",
        "copyright_status": (
            "Copyright © Balbharati — free personal download on ebalbharati.in; "
            "redistribution requires license"
        ),
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "download_allowed": False,
        "chapter_count": None,
        "availability_status": "link_verified",
        "chapters": [],
    }


def _icse_entry(
    key: str,
    class_level: int,
    subject_name: str,
    title: str,
    access_type: str = "official_external_link",
    year: str = "2025",
    publisher: str = "Official Board Syllabus (cisce.org)",
) -> dict[str, Any]:
    return {
        "source_code": "cisce_publications",
        "external_key": key,
        "board_code": "ICSE",
        "state_code": None,
        "class_level": class_level,
        "subject_code": f"ICSE_{class_level}_{subject_name[:4].upper().replace(' ', '')}",
        "subject_name": subject_name,
        "medium": "English",
        "title": title,
        "edition": "Official Regulations & Syllabus",
        "syllabus_year": year,
        "publisher": publisher,
        "source_name": "ICSE Official Portal (cisce.org)",
        "official_source_url": "https://cisce.org/",
        "document_url": "https://cisce.org/regulations-and-syllabuses-icse/"
        if access_type == "official_external_link"
        else None,
        "access_type": access_type,
        "copyright_status": (
            "Official syllabus linked on cisce.org. Prescribed private-publisher textbooks "
            "are copyrighted and not freely downloadable."
        ),
        "redistribution_allowed": False,
        "embedding_allowed": False,
        "download_allowed": False,
        "chapter_count": None,
        "availability_status": "link_verified",
        "chapters": [],
    }


INITIAL_TEXTBOOKS: list[dict[str, Any]] = [
    # ── CBSE / NCERT (Representative Classes 1–12 across English, Hindi, Urdu) ──
    _ncert_entry("ncert-c1-eng-mridang", 1, "English", "Mridang (Class 1 English)", "English"),
    _ncert_entry("ncert-c1-hin-sarangi", 1, "Hindi", "Sarangi (Class 1 Hindi)", "Hindi"),
    _ncert_entry("ncert-c1-math-joyful", 1, "Mathematics", "Joyful Mathematics (Class 1)", "English"),
    _ncert_entry("ncert-c2-eng-mridang", 2, "English", "Mridang (Class 2 English)", "English"),
    _ncert_entry("ncert-c3-math-mela", 3, "Mathematics", "Maths Mela (Class 3)", "English"),
    _ncert_entry("ncert-c4-evs-around", 4, "EVS", "Looking Around (Class 4 EVS)", "English"),
    _ncert_entry("ncert-c5-math-magic", 5, "Mathematics", "Math-Magic (Class 5)", "English"),
    _ncert_entry("ncert-c6-math-ganita", 6, "Mathematics", "Ganita Prakash (Class 6 Mathematics)", "English"),
    _ncert_entry("ncert-c6-sci-curiosity", 6, "Science", "Curiosity (Class 6 Science)", "English"),
    _ncert_entry("ncert-c7-math", 7, "Mathematics", "Mathematics (Class 7)", "English"),
    _ncert_entry("ncert-c7-sci", 7, "Science", "Science (Class 7)", "English"),
    _ncert_entry("ncert-c8-math", 8, "Mathematics", "Mathematics (Class 8)", "English"),
    _ncert_entry("ncert-c8-sci", 8, "Science", "Science (Class 8)", "English"),
    _ncert_entry(
        "ncert-c9-math-en",
        9,
        "Mathematics",
        "Mathematics (Class 9)",
        "English",
    ),
    _ncert_entry("ncert-c9-sci-en", 9, "Science", "Science (Class 9)", "English"),
    _ncert_entry("ncert-c9-sci-hi", 9, "Science", "Vigyan (Class 9 Science)", "Hindi"),
    _ncert_entry(
        "ncert-c10-math-en",
        10,
        "Mathematics",
        "Mathematics (Class 10)",
        "English",
        chapters=[
            {"chapter_number": 1, "title": "Real Numbers", "topics": ["Euclid's Division", "Prime Factorization", "Irrational Numbers"], "is_sample": True},
            {"chapter_number": 2, "title": "Polynomials", "topics": ["Zeroes of a Polynomial", "Relationship with Coefficients"], "is_sample": True},
            {"chapter_number": 3, "title": "Pair of Linear Equations in Two Variables", "topics": ["Graphical Method", "Substitution", "Elimination"], "is_sample": True},
            {"chapter_number": 4, "title": "Quadratic Equations", "topics": ["Factorisation", "Quadratic Formula", "Nature of Roots"], "is_sample": True},
        ],
    ),
    _ncert_entry("ncert-c10-math-hi", 10, "Mathematics", "Ganit (Class 10 Mathematics)", "Hindi"),
    _ncert_entry(
        "ncert-c10-sci-en",
        10,
        "Science",
        "Science (Class 10)",
        "English",
        chapters=[
            {"chapter_number": 1, "title": "Chemical Reactions and Equations", "topics": ["Balanced Equations", "Types of Reactions"], "is_sample": True},
            {"chapter_number": 2, "title": "Acids, Bases and Salts", "topics": ["pH Scale", "Common Salts"], "is_sample": True},
            {"chapter_number": 5, "title": "Life Processes", "topics": ["Nutrition", "Photosynthesis", "Respiration", "Transportation"], "is_sample": True},
            {"chapter_number": 9, "title": "Light — Reflection and Refraction", "topics": ["Spherical Mirrors", "Lenses", "Refraction"], "is_sample": True},
        ],
    ),
    _ncert_entry("ncert-c10-sci-hi", 10, "Science", "Vigyan (Class 10 Science)", "Hindi"),
    _ncert_entry("ncert-c10-sst-hist", 10, "Social Science", "India and the Contemporary World II (History)", "English"),
    _ncert_entry("ncert-c10-eng-first", 10, "English", "First Flight (Class 10 English)", "English"),
    _ncert_entry("ncert-c11-phy-1", 11, "Physics", "Physics Part I (Class 11)", "English"),
    _ncert_entry("ncert-c11-chem-1", 11, "Chemistry", "Chemistry Part I (Class 11)", "English"),
    _ncert_entry("ncert-c11-math", 11, "Mathematics", "Mathematics (Class 11)", "English"),
    _ncert_entry("ncert-c11-bio", 11, "Biology", "Biology (Class 11)", "English"),
    _ncert_entry("ncert-c12-phy-1", 12, "Physics", "Physics Part I (Class 12)", "English"),
    _ncert_entry("ncert-c12-chem-1", 12, "Chemistry", "Chemistry Part I (Class 12)", "English"),
    _ncert_entry("ncert-c12-math-1", 12, "Mathematics", "Mathematics Part I (Class 12)", "English"),
    _ncert_entry("ncert-c12-bio", 12, "Biology", "Biology (Class 12)", "English"),
    _ncert_entry("ncert-c10-urdu-jahan", 10, "Urdu", "Jaan Pehchan (Class 10 Urdu)", "Urdu"),

    # ── ICSE (Official Syllabus & Prescribed Book Guidance — NEVER labeled CISCE) ──
    _icse_entry("icse-c9-eng-syllabus", 9, "English", "ICSE Class 9 English Syllabus & Regulations"),
    _icse_entry("icse-c9-math-syllabus", 9, "Mathematics", "ICSE Class 9 Mathematics Syllabus & Regulations"),
    _icse_entry("icse-c9-sci-syllabus", 9, "Science", "ICSE Class 9 Physics, Chemistry & Biology Syllabus"),
    _icse_entry("icse-c10-eng-syllabus", 10, "English", "ICSE Class 10 English Syllabus & Prescribed Reading"),
    _icse_entry(
        "icse-c10-eng-lit",
        10,
        "English",
        "ICSE Class 10 Prescribed Literature (Publisher Edition)",
        access_type="publisher_purchase_link",
        publisher="Prescribed Private Publishers (check cisce.org list)",
    ),
    _icse_entry("icse-c10-math-syllabus", 10, "Mathematics", "ICSE Class 10 Mathematics Official Syllabus"),
    _icse_entry("icse-c10-phy-syllabus", 10, "Physics", "ICSE Class 10 Physics Official Syllabus"),
    _icse_entry("icse-c10-chem-syllabus", 10, "Chemistry", "ICSE Class 10 Chemistry Official Syllabus"),
    _icse_entry("icse-c10-bio-syllabus", 10, "Biology", "ICSE Class 10 Biology Official Syllabus"),
    _icse_entry("icse-c10-cs-syllabus", 10, "Computer Applications", "ICSE Class 10 Computer Applications Syllabus"),

    # ── Maharashtra State Board / Balbharati (verified ebalbharati.in links) ──
    _mh_entry("mh-c1-eng", 1, "English", "My English Book One (Std 1)", "English"),
    _mh_entry("mh-c1-mar", 1, "Marathi", "Marathi Balbharati (Std 1)", "Marathi"),
    _mh_entry("mh-c5-math-en", 5, "Mathematics", "Mathematics (Std 5)", "English"),
    _mh_entry("mh-c5-evs-en", 5, "EVS", "Environmental Studies Part 1 (Std 5)", "English"),
    _mh_entry("mh-c8-sci-en", 8, "Science", "General Science (Std 8)", "English"),
    _mh_entry("mh-c8-math-en", 8, "Mathematics", "Mathematics (Std 8)", "English"),
    _mh_entry("mh-c9-sci-en", 9, "Science", "Science and Technology (Std 9)", "English"),
    _mh_entry("mh-c9-math1-en", 9, "Mathematics", "Mathematics Part I — Algebra (Std 9)", "English"),
    _mh_entry("mh-c10-sci1-en", 10, "Science", "Science and Technology Part 1 (Std 10)", "English"),
    _mh_entry("mh-c10-sci2-en", 10, "Science", "Science and Technology Part 2 (Std 10)", "English"),
    _mh_entry("mh-c10-sci1-mr", 10, "Science", "Vidnyan ani Tantradnyan Bhag 1 (Std 10)", "Marathi"),
    _mh_entry("mh-c10-math1-en", 10, "Mathematics", "Mathematics Part I — Algebra (Std 10)", "English"),
    _mh_entry("mh-c10-math2-en", 10, "Mathematics", "Mathematics Part II — Geometry (Std 10)", "English"),
    _mh_entry("mh-c10-eng-hl", 10, "English", "Kumarbharati English (Std 10)", "English"),
    _mh_entry("mh-c10-mar-ll", 10, "Marathi", "Aksharbharati Marathi (Std 10)", "Marathi"),
    _mh_entry("mh-c10-hin-ll", 10, "Hindi", "Lokbharati Hindi (Std 10)", "Hindi"),
    _mh_entry("mh-c11-phy", 11, "Physics", "Physics (Std 11)", "English"),
    _mh_entry("mh-c12-phy", 12, "Physics", "Physics (Std 12)", "English"),
    _mh_entry("mh-c12-math1", 12, "Mathematics", "Mathematics & Statistics Part I (Std 12)", "English"),
    _mh_entry(
        "mh-archive-all",
        10,
        "All Subjects",
        "Balbharati Complete Textbook Archives",
        "English",
        url="https://books.ebalbharati.in/archives/",
    ),
]
