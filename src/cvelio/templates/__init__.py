"""Resume templates: a LaTeX file for the look plus a style brief for the writing."""
from dataclasses import dataclass
from importlib import resources


@dataclass(frozen=True)
class Template:
    name: str
    audience: str
    pages: int
    fontsize: float
    brief: str

    def tex(self) -> str:
        return resources.files(__package__).joinpath(f"{self.name}.tex").read_text(encoding="utf-8")


TEMPLATES = {
    t.name: t
    for t in (
        Template(
            "corporate",
            "Large enterprises, banks, consultancies, government",
            2,
            11,
            "Audience: recruiters and hiring managers at a large, formal organisation. "
            "Tone: formal and measured, no contractions. Emphasise scale, "
            "reliability, compliance, security, process and work across teams and stakeholders. "
            "Section order: Professional Summary, Experience, Skills, Education, Certifications.",
        ),
        Template(
            "engineering",
            "Tech companies, AI labs, and product engineering teams",
            2,
            10.5,
            "Audience: engineering leads, staff/principal engineers, and CTOs. Tone: direct, "
            "high-signal, and concrete, with zero filler. Emphasise systems architecture, "
            "scale, latency/reliability numbers, end-to-end ownership, and shipped projects. "
            "Section order: Summary, Skills, Experience, Projects (use heading \"Projects\" or "
            "\"Independent Projects\", never \"Selected Project\", when relevant projects exist "
            "in the profile or evidence), Education, Certifications.",
        ),
        Template(
            "academic",
            "Universities, research labs, grants, graduate programmes",
            2,
            11,
            "Audience: a faculty or research hiring committee. Tone: precise and sober, no sales "
            "language. Emphasise methods, rigour, research, publications, teaching and mentoring "
            "where the profile has them; never invent academic output. "
            "Section order: Research Interests or Summary, Education, Research and Professional "
            "Experience, Publications, Teaching, Skills, Awards. Include only sections the "
            "profile can fill.",
        ),
    )
}
DEFAULT_TEMPLATE = "corporate"
