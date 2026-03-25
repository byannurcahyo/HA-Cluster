"""Generate TCExam module and subject records using Faker."""

from typing import Any

from faker import Faker

fake = Faker("id_ID")  # Indonesian locale

# Education-themed subject prefixes for realistic naming
_SUBJECT_PREFIXES: list[str] = [
    "Pengantar",
    "Lanjutan",
    "Dasar-Dasar",
    "Prinsip",
]

_TOPIC_POOL: list[str] = [
    "Jaringan Komputer",
    "Sistem Operasi",
    "Pemrograman Web",
    "Database",
    "Keamanan Siber",
    "Administrasi Server",
    "Cloud Computing",
    "DevOps",
    "Mobile Development",
    "Desain Grafis",
    "Multimedia",
    "Hardware Komputer",
    "Troubleshooting",
    "Routing dan Switching",
    "Wireless Network",
    "Internet of Things",
    "Virtualisasi",
    "Microcontroller",
    "Robotika",
    "Kewirausahaan Digital",
]


def generate_modules(num_modules: int = 5) -> list[dict[str, Any]]:
    """Generate module records for ``tce_modules``.

    Args:
        num_modules: Number of modules to create.

    Returns:
        A list of dicts with module fields.
    """
    modules: list[dict[str, Any]] = []
    for i in range(num_modules):
        modules.append(
                {
                    "module_name": f"Module {i + 1}: {fake.catch_phrase()}",
                    "module_enabled": True,
                }
            )
    return modules


def generate_subjects(
    module_ids: list[int],
    subjects_per_module: int = 4,
) -> list[dict[str, Any]]:
    """Generate subject records for ``tce_subjects``.

    Each module receives *subjects_per_module* subjects drawn from the
    education-themed topic pool.

    Args:
        module_ids: Database-assigned module IDs (one per module).
        subjects_per_module: Number of subjects per module.

    Returns:
        A list of dicts with subject fields.
    """
    subjects: list[dict[str, Any]] = []
    topic_idx: int = 0

    for mod_id in module_ids:
        for _ in range(subjects_per_module):
            prefix: str = _SUBJECT_PREFIXES[topic_idx % len(_SUBJECT_PREFIXES)]
            topic: str = _TOPIC_POOL[topic_idx % len(_TOPIC_POOL)]
            subjects.append(
                {
                    "subject_name": f"{prefix} {topic}",
                    "subject_description": fake.paragraph(nb_sentences=3),
                    "subject_enabled": True,
                    "subject_module_id": mod_id,
                }
            )
            topic_idx += 1

    return subjects
