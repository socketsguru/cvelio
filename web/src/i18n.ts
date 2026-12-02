export type Locale = 'en' | 'es';

export interface TemplatePreview {
  id: 'corporate' | 'engineering' | 'academic';
  label: string;
  badge: string;
  audience: string;
  specs: string;
  summary: string;
  command: string;
  sheet: {
    name: string;
    headline: string;
    contact: string[];
    section1: string;
    roleTitle: string;
    roleOrg: string;
    roleDates: string;
    bullets: string[];
    section2: string;
    skillsLabel: string;
    skillsList: string;
  };
}

export interface Copy {
  lang: Locale;
  title: string;
  description: string;
  skipToContent: string;
  navLabel: string;
  nav: {
    workflow: string;
    templates: string;
    privacy: string;
    providers: string;
    docs: string;
    github: string;
    switchLangLabel: string;
    switchLangCode: string;
    switchLangHref: string;
  };
  docsUrl: string;
  hero: {
    eyebrow: string;
    h1Line1: string;
    h1Line2: string;
    lead: string;
    primaryCta: string;
    secondaryCta: string;
    copyLabel: string;
    copiedLabel: string;
    command: string;
    terminalCaption: string;
    sheetCaption: string;
    terminalLines: {
      prompt: string;
      cmd: string;
      status: string;
      rows: { tpl: string; ats: string; backed: string; req: string; score: string; best?: boolean }[];
      note: string;
    };
  };
  metrics: { value: string; label: string }[];
  workflow: {
    eyebrow: string;
    heading: string;
    intro: string;
    steps: { num: string; title: string; cmd: string; body: string }[];
  };
  templates: {
    eyebrow: string;
    heading: string;
    intro: string;
    tablistLabel: string;
    audienceLabel: string;
    specsLabel: string;
    commandLabel: string;
    items: TemplatePreview[];
  };
  privacy: {
    eyebrow: string;
    heading: string;
    intro: string;
    cards: { tag: string; title: string; body: string; points: string[] }[];
  };
  providers: {
    eyebrow: string;
    heading: string;
    intro: string;
    caption: string;
    headers: [string, string, string, string];
    rows: [string, string, string, string][];
    secretsNote: string;
  };
  quickstart: {
    eyebrow: string;
    heading: string;
    intro: string;
    steps: { label: string; cmd: string }[];
    docsCta: string;
  };
  footer: {
    tagline: string;
    license: string;
    docsEn: string;
    docsEs: string;
    github: string;
    byDurazno: string;
  };
}

export const COPY: Record<Locale, Copy> = {
  en: {
    lang: 'en',
    title: 'Cvelio — One career profile, tailored LaTeX PDFs per application',
    description:
      'Local-first open-source CLI that turns one YAML career profile into tailored Latin Modern LaTeX PDF resumes with local PII redaction and deterministic fit scoring.',
    skipToContent: 'Skip to main content',
    navLabel: 'Primary',
    nav: {
      workflow: 'Workflow',
      templates: 'Templates',
      privacy: 'Privacy & Honesty',
      providers: 'Providers',
      docs: 'Docs',
      github: 'GitHub',
      switchLangLabel: 'Cambiar a Español',
      switchLangCode: 'ES',
      switchLangHref: '/es/',
    },
    docsUrl: 'https://docs.cvelio.durazno.org/',
    hero: {
      eyebrow: 'Open Source · Local-First · LaTeX + LLMs',
      h1Line1: 'One career profile.',
      h1Line2: 'Tailored LaTeX resumes for every posting.',
      lead: 'Keep a single YAML source of truth on your machine. Pipe any job posting—or just a role title—into Cvelio to redact your personal identity, draft across Anthropic, Gemini, or OpenRouter, compile clean Latin Modern PDFs with Tectonic, and score every variant deterministically.',
      primaryCta: 'Read the documentation',
      secondaryCta: 'View on GitHub',
      copyLabel: 'Copy command',
      copiedLabel: 'Copied',
      command: 'pbpaste | make cv COMPANY=Stripe',
      terminalCaption: 'Deterministic comparison after local Tectonic build',
      sheetCaption: 'Latin Modern PDF · zero .aux/.log clutter',
      terminalLines: {
        prompt: '$',
        cmd: 'pbpaste | make cv COMPANY=Stripe',
        status: 'Writing 3 resumes (gap filling: adjacent):',
        rows: [
          { tpl: 'engineering', ats: '14/16 (88%)', backed: '14/16 (88%)', req: '5/5', score: '94/100', best: true },
          { tpl: 'corporate', ats: '12/16 (75%)', backed: '12/16 (75%)', req: '4/5 + 1 partial', score: '83/100' },
          { tpl: 'academic', ats: '10/16 (63%)', backed: '10/16 (63%)', req: '4/5', score: '74/100' },
        ],
        note: 'Recommended · engineering · 94/100 · Shows Distributed Systems, Go & Cloud APIs',
      },
    },
    metrics: [
      { value: '3', label: 'Latin Modern LaTeX templates' },
      { value: '0', label: 'PII sent to external models' },
      { value: '100%', label: 'Local deterministic PDF scoring' },
      { value: 'Unlicense', label: 'Public domain, zero vendor lock-in' },
    ],
    workflow: {
      eyebrow: 'How it works',
      heading: 'Three commands from career facts to clean PDFs.',
      intro: 'No cloud dashboard, no subscription, and no fragile word-processor formatting. Everything lives as plain text under ~/.config/cvelio/.',
      steps: [
        {
          num: '01',
          title: 'Capture your facts once',
          cmd: 'make init FROM="resume.pdf" && make enrich',
          body: 'Import existing resumes or notes into profile.yaml, then pull public and private GitHub repository metadata (never source code) and LinkedIn posts into separate evidence/*.yaml files.',
        },
        {
          num: '02',
          title: 'Tailor & auto-fit with LaTeX',
          cmd: 'pbpaste | make cv COMPANY=Stripe',
          body: 'Pipe any posting—or pass ROLE="Backend Developer" MARKET="US Remote" to synthesize from local history. Tectonic compiles Latin Modern PDFs and automatically nudges font size and margins to avoid stray lines.',
        },
        {
          num: '03',
          title: 'Compare & version cleanly',
          cmd: 'output/stripe/engineering/ana-torres-backend-engineer.pdf',
          body: 'Every PDF is scored locally against literal posting keywords and profile evidence. Rebuilds archive older PDFs into YYYY-MM-DD/ folders under flock locks and log SHA-256 provenance outside the PDF.',
        },
      ],
    },
    templates: {
      eyebrow: 'Typesetting',
      heading: 'Three LaTeX layouts tuned for different rooms.',
      intro: 'Every template renders in Latin Modern via Tectonic with strict LaTeX escaping, clickable links, and automatic page-count fitting.',
      tablistLabel: 'Resume templates',
      audienceLabel: 'Best for',
      specsLabel: 'Typesetting',
      commandLabel: 'Build this style',
      items: [
        {
          id: 'corporate',
          label: 'Corporate',
          badge: 'Default',
          audience: 'Enterprises, banks, consultancies, and government',
          specs: '11 pt Latin Modern serif · black ink · ruled uppercase headings · 2 pages',
          summary: 'Formal and measured register with no contractions. Highlights operational scale, reliability, security compliance, and cross-team delivery.',
          command: 'pbpaste | make cv TEMPLATE=corporate',
          sheet: {
            name: 'ANA TORRES',
            headline: 'Principal Software Engineer · Platform & Compliance',
            contact: ['Guadalajara, Mexico', 'ana@example.com', 'linkedin.com/in/ana-torres'],
            section1: 'EXPERIENCE',
            roleTitle: 'Staff Platform Engineer',
            roleOrg: 'Rutalia Financial Systems',
            roleDates: 'Mar 2022 – Present',
            bullets: [
              'Architected Go payment services serving 40k requests/min with 99.99% uptime across three regions.',
              'Led SOC 2 Type II infrastructure controls and automated deployment audits across 14 engineering teams.',
            ],
            section2: 'SKILLS',
            skillsLabel: 'Cloud & Architecture',
            skillsList: 'Go, PostgreSQL, AWS (EC2, S3, IAM), Terraform, CI/CD, Observability',
          },
        },
        {
          id: 'engineering',
          label: 'Engineering',
          badge: 'High-signal',
          audience: 'Tech companies, AI labs, and product engineering teams',
          specs: '10.5 pt Latin Modern · #111827 ink & #334155 slate rules · compact .68in margins',
          summary: 'Direct, zero-filler layout crafted for staff engineers and CTOs. Puts architecture, latency/reliability numbers, end-to-end ownership, and shipped projects up front.',
          command: 'pbpaste | make cv TEMPLATE=engineering',
          sheet: {
            name: 'Ana Torres',
            headline: 'Senior Distributed Systems & Backend Engineer',
            contact: ['Guadalajara, MX', 'ana@example.com', 'github.com/anadev'],
            section1: 'EXPERIENCE',
            roleTitle: 'Staff Platform Engineer',
            roleOrg: 'Rutalia',
            roleDates: '2022 – Present',
            bullets: [
              'Cut p99 settlement latency from 420 ms to 68 ms by replacing synchronous RPC hops with idempotent Go workers.',
              'Built zero-downtime PostgreSQL partition rollouts and GitHub Actions release pipelines used by 60+ engineers.',
            ],
            section2: 'TECHNICAL SKILLS',
            skillsLabel: 'Systems & Infrastructure',
            skillsList: 'Go, Python, Rust, PostgreSQL, Redis, Docker, GitHub Actions, AWS',
          },
        },
        {
          id: 'academic',
          label: 'Academic',
          badge: 'CV style',
          audience: 'Universities, research labs, grants, and graduate programmes',
          specs: '11 pt Latin Modern · small-caps headings · #7A1F2B burgundy rules · 1in margins',
          summary: 'Quiet, dense scholarly layout with page numbering. Emphasizes education, methods, rigor, publications, teaching, and mentoring without marketing prose.',
          command: 'pbpaste | make cv TEMPLATE=academic',
          sheet: {
            name: 'Ana Torres',
            headline: 'Distributed Systems Researcher & Software Engineer',
            contact: ['Guadalajara, Mexico', 'ana@example.com', 'orcid.org/0000-0002-1825-0097'],
            section1: 'Research & Professional Experience',
            roleTitle: 'Lead Systems Engineer',
            roleOrg: 'Rutalia Research Group',
            roleDates: '2022 – Present',
            bullets: [
              'Designed deterministic verification harnesses for fault-tolerant ledger replication protocols.',
              'Mentored six graduate interns on reproducible benchmarking and automated telemetry collection.',
            ],
            section2: 'Methods & Computing',
            skillsLabel: 'Systems & Verification',
            skillsList: 'Go, Rust, LaTeX, Formal Testing, PostgreSQL, Linux Performance Analysis',
          },
        },
      ],
    },
    privacy: {
      eyebrow: 'Trust by design',
      heading: 'Private by default. Honest about every claim.',
      intro: 'Built so you never leak personal identifiers to an API and never accidentally submit an unverified draft.',
      cards: [
        {
          tag: 'Local PII Redaction',
          title: 'Your identity stays on your laptop.',
          body: 'Before calling any model during make cv, Cvelio strips your name, contact details, handles, and custom private_values, masking every occurrence across profile and evidence to [withheld].',
          points: [
            'Removes name, email, phone (including digit formatting variants), and location.',
            'Extracts and masks personal GitHub and LinkedIn handles automatically.',
            'Re-injects real contact headers locally right before Tectonic renders the PDF.',
          ],
        },
        {
          tag: 'Pareto Gap Policy',
          title: 'Zero hallucinations, explicit watermarks.',
          body: 'Control gap framing with FILL=0..1. Default FILL=0.8 highlights demonstrated transferable work using the tools you actually used—never weak “Familiar with” filler.',
          points: [
            'Employers, titles, dates, degrees, certifications, and numbers never change.',
            'FILL > 0.8 stamps a diagonal DRAFT / UNVERIFIED CLAIMS watermark unless FORCE=1.',
            'Every build ends with a deterministic local score extracted directly from the PDF.',
          ],
        },
      ],
    },
    providers: {
      eyebrow: 'Model-agnostic',
      heading: 'Three providers. Zero SDK lock-in.',
      intro: 'Pure standard-library HTTP clients with automatic retry on transient errors, multi-provider shuffling across templates, and flexible secret storage.',
      caption: 'Supported LLM providers and default models in Cvelio',
      headers: ['Provider', 'Environment Key', 'Default Model', 'Best For'],
      rows: [
        ['anthropic', 'ANTHROPIC_API_KEY', 'claude-opus-5-5', 'Deep reasoning & crisp executive / engineering writing'],
        ['gemini', 'GEMINI_API_KEY', 'gemini-3.8-flash', 'Fast multi-template drafting via Google AI Studio'],
        ['openrouter', 'OPENROUTER_API_KEY', '~openai/gpt-terra-latest', 'Rolling frontier alias & easy model overrides'],
      ],
      secretsNote: 'Load keys from your shell environment, a local .env file, ~/.config/cvelio/config.yaml, or AWS Systems Manager Parameter Store.',
    },
    quickstart: {
      eyebrow: 'Get started in 2 minutes',
      heading: 'Clone, initialize, pipe a posting.',
      intro: 'Requires uv, GNU Make, Tectonic, and one API key.',
      steps: [
        { label: 'Install Tectonic (macOS)', cmd: 'brew install tectonic' },
        { label: 'Clone and set up your profile', cmd: 'git clone https://github.com/socketsguru/cvelio.git && cd cvelio && make init' },
        { label: 'Refresh GitHub / LinkedIn evidence', cmd: 'make enrich' },
        { label: 'Tailor all three PDFs from clipboard', cmd: 'pbpaste | make cv COMPANY=Stripe' },
      ],
      docsCta: 'Explore the full guide →',
    },
    footer: {
      tagline: 'One career profile, tailored LaTeX PDFs per application.',
      license: 'Public domain under the Unlicense.',
      docsEn: 'Docs (EN)',
      docsEs: 'Docs (ES)',
      github: 'GitHub',
      byDurazno: 'A Durazno project',
    },
  },
  es: {
    lang: 'es',
    title: 'Cvelio — Un solo perfil profesional, CVs en LaTeX a medida por vacante',
    description:
      'CLI open-source y local-first que convierte un perfil YAML en CVs PDF de LaTeX en Latin Modern adaptados a cada vacante, con redacción local de identidad y puntuación determinista.',
    skipToContent: 'Ir al contenido principal',
    navLabel: 'Principal',
    nav: {
      workflow: 'Flujo',
      templates: 'Plantillas',
      privacy: 'Privacidad y rigor',
      providers: 'Proveedores',
      docs: 'Docs',
      github: 'GitHub',
      switchLangLabel: 'Switch to English',
      switchLangCode: 'EN',
      switchLangHref: '/',
    },
    docsUrl: 'https://docs.cvelio.durazno.org/es/',
    hero: {
      eyebrow: 'Open Source · Local-First · LaTeX + LLMs',
      h1Line1: 'Un solo perfil profesional.',
      h1Line2: 'CVs en LaTeX a medida para cada vacante.',
      lead: 'Mantén una sola fuente de verdad en YAML en tu máquina. Pasa cualquier vacante —o solo el título de un puesto— a Cvelio para redactar tus datos personales antes de llamar a Anthropic, Gemini u OpenRouter, compilar PDFs impecables en Latin Modern con Tectonic y comparar cada versión de forma determinista.',
      primaryCta: 'Leer la documentación',
      secondaryCta: 'Ver en GitHub',
      copyLabel: 'Copiar comando',
      copiedLabel: 'Copiado',
      command: 'pbpaste | make cv COMPANY=Stripe',
      terminalCaption: 'Comparación determinista tras compilar localmente con Tectonic',
      sheetCaption: 'PDF en Latin Modern · cero archivos .aux/.log',
      terminalLines: {
        prompt: '$',
        cmd: 'pbpaste | make cv COMPANY=Stripe',
        status: 'Writing 3 resumes (gap filling: adjacent):',
        rows: [
          { tpl: 'engineering', ats: '14/16 (88%)', backed: '14/16 (88%)', req: '5/5', score: '94/100', best: true },
          { tpl: 'corporate', ats: '12/16 (75%)', backed: '12/16 (75%)', req: '4/5 + 1 partial', score: '83/100' },
          { tpl: 'academic', ats: '10/16 (63%)', backed: '10/16 (63%)', req: '4/5', score: '74/100' },
        ],
        note: 'Recommended · engineering · 94/100 · Shows Distributed Systems, Go & Cloud APIs',
      },
    },
    metrics: [
      { value: '3', label: 'Plantillas LaTeX en Latin Modern' },
      { value: '0', label: 'Datos personales enviados a modelos' },
      { value: '100%', label: 'Evaluación local determinista del PDF' },
      { value: 'Unlicense', label: 'Dominio público, sin ataduras' },
    ],
    workflow: {
      eyebrow: 'Cómo funciona',
      heading: 'Tres comandos: de tu trayectoria a PDFs limpios.',
      intro: 'Sin paneles en la nube, sin suscripciones y sin pelear con márgenes de procesadores de texto. Todo vive como texto plano en ~/.config/cvelio/.',
      steps: [
        {
          num: '01',
          title: 'Captura tu historia una sola vez',
          cmd: 'make init FROM="cv.pdf" && make enrich',
          body: 'Importa CVs o notas existentes a profile.yaml y extrae metadatos de tus repositorios de GitHub (nunca código fuente) y publicaciones de LinkedIn en archivos evidence/*.yaml separados.',
        },
        {
          num: '02',
          title: 'Adapta y ajusta páginas en LaTeX',
          cmd: 'pbpaste | make cv COMPANY=Stripe',
          body: 'Pega cualquier vacante —o usa ROLE="Backend Developer" MARKET="LATAM hybrid" para sintetizar requisitos desde tu historial. Tectonic compila en Latin Modern y ajusta fuente y márgenes automáticamente.',
        },
        {
          num: '03',
          title: 'Compara y versiona sin desorden',
          cmd: 'output/stripe/engineering/ana-torres-backend-engineer.pdf',
          body: 'Cada PDF se evalúa localmente contra palabras clave literales y evidencia de tu perfil. Las reconstrucciones archivan versiones previas en carpetas YYYY-MM-DD/ con bloqueo flock y registro SHA-256.',
        },
      ],
    },
    templates: {
      eyebrow: 'Tipografía',
      heading: 'Tres diseños LaTeX pensados para distintos comités.',
      intro: 'Cada plantilla se compila en Latin Modern mediante Tectonic con escape estricto de LaTeX, enlaces clicables y ajuste automático de extensión.',
      tablistLabel: 'Plantillas de currículum',
      audienceLabel: 'Ideal para',
      specsLabel: 'Composición',
      commandLabel: 'Compilar este estilo',
      items: [
        {
          id: 'corporate',
          label: 'Corporate',
          badge: 'Por defecto',
          audience: 'Corporativos, bancos, consultoras y sector público',
          specs: 'Latin Modern serif 11 pt · tinta negra · encabezados con línea · 2 páginas',
          summary: 'Registro formal y medido. Destaca escala operativa, confiabilidad, cumplimiento de seguridad y entrega coordinada entre equipos.',
          command: 'pbpaste | make cv TEMPLATE=corporate',
          sheet: {
            name: 'ANA TORRES',
            headline: 'Ingeniera Principal de Software · Plataforma y Cumplimiento',
            contact: ['Guadalajara, México', 'ana@example.com', 'linkedin.com/in/ana-torres'],
            section1: 'EXPERIENCIA',
            roleTitle: 'Staff Platform Engineer',
            roleOrg: 'Rutalia Financial Systems',
            roleDates: 'Mar 2022 – Presente',
            bullets: [
              'Diseñó servicios de pagos en Go con 40k peticiones/min y 99.99% de disponibilidad en tres regiones.',
              'Lideró controles de infraestructura SOC 2 Tipo II y auditorías automatizadas de despliegue en 14 equipos.',
            ],
            section2: 'HABILIDADES',
            skillsLabel: 'Nube y Arquitectura',
            skillsList: 'Go, PostgreSQL, AWS (EC2, S3, IAM), Terraform, CI/CD, Observabilidad',
          },
        },
        {
          id: 'engineering',
          label: 'Engineering',
          badge: 'Alta señal',
          audience: 'Empresas de tecnología, laboratorios de IA y equipos de producto',
          specs: 'Latin Modern 10.5 pt · tinta #111827 y líneas slate #334155 · márgenes .68in',
          summary: 'Diseño directo y sin relleno para leads técnicos y CTOs. Prioriza arquitectura, métricas de latencia/confiabilidad, propiedad integral y proyectos en producción.',
          command: 'pbpaste | make cv TEMPLATE=engineering',
          sheet: {
            name: 'Ana Torres',
            headline: 'Ingeniera Senior de Sistemas Distribuidos y Backend',
            contact: ['Guadalajara, MX', 'ana@example.com', 'github.com/anadev'],
            section1: 'EXPERIENCIA',
            roleTitle: 'Staff Platform Engineer',
            roleOrg: 'Rutalia',
            roleDates: '2022 – Presente',
            bullets: [
              'Redujo latencia p99 de liquidación de 420 ms a 68 ms reemplazando saltos RPC síncronos por workers en Go.',
              'Implementó particionado de PostgreSQL sin tiempo muerto y pipelines de GitHub Actions usados por 60+ ingenieros.',
            ],
            section2: 'HABILIDADES TÉCNICAS',
            skillsLabel: 'Sistemas e Infraestructura',
            skillsList: 'Go, Python, Rust, PostgreSQL, Redis, Docker, GitHub Actions, AWS',
          },
        },
        {
          id: 'academic',
          label: 'Academic',
          badge: 'Estilo CV',
          audience: 'Universidades, centros de investigación, becas y posgrados',
          specs: 'Latin Modern 11 pt · versalitas · líneas borgoña #7A1F2B · márgenes 1in',
          summary: 'Maquetación sobria y densa con numeración de página. Pone al frente formación académica, rigor metodológico, publicaciones, docencia y mentoría.',
          command: 'pbpaste | make cv TEMPLATE=academic',
          sheet: {
            name: 'Ana Torres',
            headline: 'Investigadora en Sistemas Distribuidos e Ingeniera de Software',
            contact: ['Guadalajara, México', 'ana@example.com', 'orcid.org/0000-0002-1825-0097'],
            section1: 'Experiencia de Investigación y Profesional',
            roleTitle: 'Ingeniera Líder de Sistemas',
            roleOrg: 'Rutalia Research Group',
            roleDates: '2022 – Presente',
            bullets: [
              'Diseñó entornos deterministas de verificación para protocolos de replicación tolerantes a fallos.',
              'Asesoró a seis becarios de posgrado en benchmarks reproducibles y recolección automatizada de telemetría.',
            ],
            section2: 'Métodos y Cómputo',
            skillsLabel: 'Sistemas y Verificación',
            skillsList: 'Go, Rust, LaTeX, Pruebas Formales, PostgreSQL, Análisis de Rendimiento en Linux',
          },
        },
      ],
    },
    privacy: {
      eyebrow: 'Confianza por diseño',
      heading: 'Privado por defecto. Honesto en cada afirmación.',
      intro: 'Pensado para no filtrar datos personales a APIs externas ni enviar borradores sin verificar por accidente.',
      cards: [
        {
          tag: 'Redacción local de PII',
          title: 'Tu identidad nunca sale de tu equipo.',
          body: 'Antes de llamar a cualquier modelo en make cv, Cvelio retira nombre, contacto, usuarios y valores de private_values, enmascarando cada aparición como [withheld].',
          points: [
            'Elimina nombre, correo, teléfono (incluso variantes de formato) y ubicación.',
            'Detecta y oculta automáticamente handles personales de GitHub y LinkedIn.',
            'Reinyecta tus encabezados reales localmente justo antes de compilar con Tectonic.',
          ],
        },
        {
          tag: 'Política Pareto de brechas',
          title: 'Sin alucinaciones, con marcas de agua claras.',
          body: 'Controla el margen de adaptación con FILL=0..1. El valor por defecto FILL=0.8 destaca experiencia transferible demostrada con tus herramientas reales —sin fórmulas débiles como “Familiaridad con”.',
          points: [
            'Empresas, puestos, fechas, títulos, certificaciones y cifras nunca se alteran.',
            'FILL > 0.8 estampa una marca diagonal DRAFT / UNVERIFIED CLAIMS salvo con FORCE=1.',
            'Cada compilación cierra con una puntuación local determinista extraída directo del PDF.',
          ],
        },
      ],
    },
    providers: {
      eyebrow: 'Agnóstico de modelos',
      heading: 'Tres proveedores. Cero dependencia de SDKs.',
      intro: 'Clientes HTTP en biblioteca estándar con reintentos ante fallos transitorios, rotación multi-proveedor por plantilla y gestión flexible de secretos.',
      caption: 'Proveedores LLM soportados y modelos por defecto en Cvelio',
      headers: ['Proveedor', 'Variable de entorno', 'Modelo por defecto', 'Ideal para'],
      rows: [
        ['anthropic', 'ANTHROPIC_API_KEY', 'claude-opus-5-5', 'Razonamiento profundo y redacción ejecutiva o técnica'],
        ['gemini', 'GEMINI_API_KEY', 'gemini-3.8-flash', 'Generación ultrarrápida multi-plantilla vía Google AI Studio'],
        ['openrouter', 'OPENROUTER_API_KEY', '~openai/gpt-terra-latest', 'Alias actualizado automáticamente y cambio flexible de modelos'],
      ],
      secretsNote: 'Carga tus claves desde tu shell, un archivo .env local, ~/.config/cvelio/config.yaml o AWS Systems Manager Parameter Store.',
    },
    quickstart: {
      eyebrow: 'Empieza en 2 minutos',
      heading: 'Clona, inicializa, pasa una vacante.',
      intro: 'Requiere uv, GNU Make, Tectonic y una clave API.',
      steps: [
        { label: 'Instala Tectonic (macOS)', cmd: 'brew install tectonic' },
        { label: 'Clona e inicializa tu perfil', cmd: 'git clone https://github.com/socketsguru/cvelio.git && cd cvelio && make init' },
        { label: 'Recopila evidencia de GitHub y LinkedIn', cmd: 'make enrich' },
        { label: 'Genera las tres plantillas desde el portapapeles', cmd: 'pbpaste | make cv COMPANY=Stripe' },
      ],
      docsCta: 'Explorar la guía completa →',
    },
    footer: {
      tagline: 'Un solo perfil profesional, CVs en LaTeX a medida para cada vacante.',
      license: 'Dominio público bajo la licencia Unlicense.',
      docsEn: 'Docs (EN)',
      docsEs: 'Docs (ES)',
      github: 'GitHub',
      byDurazno: 'Un proyecto de Durazno',
    },
  },
};
