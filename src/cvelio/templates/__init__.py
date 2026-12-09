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
            10.5,
            "Audience: recruiters and hiring managers at a large, formal organisation. "
            "Tone: formal and measured, no contractions. Emphasise scale, "
            "reliability, compliance, security, process and work across teams and stakeholders. "
            "Section order: Professional Summary, Experience, Skills, Education, Certifications.",
        ),
        Template(
            "engineering",
            "Tech companies, AI labs, and systems/backend engineering teams",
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
            "modern",
            "Startups, product & AI teams, and customer-facing technical roles",
            2,
            10,
            "Audience: hiring managers, founders, and product or AI leaders at fast-moving tech "
            "companies and startups. Tone: crisp, clear, and outcomes-first with zero buzzwords. "
            "Emphasise shipped products, customer impact, measurable business outcomes, rapid "
            "iteration, and cross-functional delivery. "
            "Section order: Summary, Experience, Skills, Projects (use heading \"Projects\" or "
            "\"Independent Projects\", never \"Selected Project\", when relevant projects exist "
            "in the profile or evidence), Education, Certifications.",
        ),
    )
}
DEFAULT_TEMPLATE = "corporate"
