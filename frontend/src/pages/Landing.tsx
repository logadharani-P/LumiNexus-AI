import { motion } from "framer-motion";
import {
  ArrowRight,
  BadgeCheck,
  Building2,
  CheckCircle2,
  Database,
  FileJson,
  ImagePlus,
  MapPin,
  MessageCircle,
  PieChart,
  ShieldCheck,
  Sparkles,
  UserRound,
  Volume2,
  Wrench,
  Zap,
} from "lucide-react";
import { Link } from "react-router-dom";
import { AiOrb } from "../components/AiOrb";
import { Badge, Button } from "../components/ui";

const fadeUp = {
  hidden: { opacity: 0, y: 24 },
  show: { opacity: 1, y: 0, transition: { duration: 0.6, ease: [0.22, 1, 0.36, 1] } },
};

const problems = [
  {
    icon: MapPin,
    title: "Faults are reported in fragments",
    text: "Residents describe a dark street, a landmark or a GPS point. The assistant resolves that to a registered asset instead of forcing a manual code search.",
  },
  {
    icon: Wrench,
    title: "Dispatch is manual and reactive",
    text: "Eligibility, distance, skills, workload and rejection history should guide assignment, with escalation when no suitable employee remains.",
  },
  {
    icon: ImagePlus,
    title: "A photo is not proof of repair",
    text: "Completion evidence is recorded and reviewed by a municipal officer. The system never treats an image as automatic verification.",
  },
  {
    icon: ShieldCheck,
    title: "Records need provenance",
    text: "Official, imported-unverified and demonstration records must be distinguishable, with source, quality and verification history.",
  },
];

const roles = [
  {
    icon: UserRound,
    title: "Citizen",
    text: "Report in Tamil or English, share location or a photo, ask for duplicate detection, and track the real complaint reference and status.",
    bullets: ["Complaint history and updates", "Location and image assistance", "Only your own records"],
  },
  {
    icon: Wrench,
    title: "Maintenance employee",
    text: "See assigned work, accept or reject with a reason, start and update tasks, upload completion evidence, and prepare leave without attendance tracking.",
    bullets: ["Distance, skills and workload-aware assignment", "Reassignment and escalation rules", "Evidence plus municipal verification"],
  },
  {
    icon: Building2,
    title: "Municipal authority",
    text: "Search assets and complaints, review tasks and employee workload, verify completed work, decide leave, inspect provenance and review analytics.",
    bullets: ["Approval-gated consequential actions", "Actual database-backed summaries", "Audit trail and import provenance"],
  },
];

const steps = [
  "Citizen describes the fault in plain language, with location and optional evidence.",
  "The agent identifies the asset, checks duplicates and registers the complaint through the backend.",
  "An eligible employee is assigned by the municipal workflow; the employee accepts, works and submits evidence.",
  "A municipal officer verifies the record and updates the streetlight status. The citizen sees the real reference and status.",
];

const accounts: [string, string, typeof UserRound][] = [
  ["Citizen", "citizen@luminexus.demo", UserRound],
  ["Employee", "employee.arun@luminexus.demo", Wrench],
  ["Employee", "employee.meena@luminexus.demo", Wrench],
  ["Employee", "employee.kumar@luminexus.demo", Wrench],
  ["Municipal officer", "officer@luminexus.gov.in", Building2],
];

const workflow: [string, string, typeof UserRound][] = [
  ["Citizen", "Reports the fault in natural language", MessageCircle],
  ["AI agent", "Resolves the asset, checks duplicates, registers the complaint", Zap],
  ["Employee", "Accepts, works and submits completion evidence", Wrench],
  ["Municipal", "Reviews evidence and verifies before closure", BadgeCheck],
];

export function Landing() {
  return (
    <div className="min-h-screen bg-ivory-100 text-espresso">
      <header className="sticky top-0 z-40 border-b border-coffee-200/15 bg-ivory-100/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-4">
          <Link to="/" className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-coffee-700 text-ivory shadow-gold">
              <Zap className="h-5 w-5" />
            </span>
            <span>
              <span className="block font-display text-lg font-semibold leading-tight">Luminexus AI</span>
              <span className="block text-xs text-coffee-700/60">Smarter streets. Brighter cities.</span>
            </span>
          </Link>
          <nav className="hidden items-center gap-6 text-sm font-medium text-coffee-900/70 md:flex">
            <a href="#about">About</a>
            <a href="#problem">Problem</a>
            <a href="#how">How it works</a>
            <a href="#roles">Roles</a>
            <a href="#data">Data</a>
          </nav>
          <div className="flex items-center gap-2">
            <Link to="/login">
              <Button variant="ghost">Sign in</Button>
            </Link>
            <Link to="/register">
              <Button>Get started</Button>
            </Link>
          </div>
        </div>
      </header>

      <main>
        <section className="relative overflow-hidden">
          <div className="pointer-events-none absolute -left-24 top-10 h-[420px] w-[420px] rounded-full bg-gold-300/25 blur-3xl" />
          <div className="pointer-events-none absolute right-0 top-40 h-[360px] w-[360px] rounded-full bg-coffee-300/20 blur-3xl" />
          <div className="mx-auto grid max-w-7xl items-center gap-12 px-5 py-14 lg:grid-cols-[1.08fr_0.92fr] lg:py-20">
            <motion.div initial="hidden" animate="show" variants={fadeUp}>
              <Badge tone="gold" className="mb-4">
                <Sparkles className="mr-1 h-3 w-3" /> Pudukkottai pilot · AI-assisted municipal operations
              </Badge>
              <h1 className="max-w-3xl font-display text-4xl font-semibold leading-[1.08] sm:text-5xl lg:text-6xl">
                Smarter Streets. Brighter Cities.
              </h1>
              <p className="mt-5 max-w-xl text-lg leading-relaxed text-coffee-900/75">
                Luminexus AI gives citizens, maintenance employees and municipal officials one
                tool-backed workflow: report a fault, resolve it to a real asset, assign the right
                employee, collect evidence, and require municipal verification before a repair is
                treated as complete.
              </p>
              <div className="mt-7 flex flex-wrap gap-3">
                <Link to="/register">
                  <Button size="lg">
                    Get started <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
                <a href="#how">
                  <Button size="lg" variant="outline">
                    Explore platform
                  </Button>
                </a>
              </div>
              <div className="mt-6 flex flex-wrap gap-x-5 gap-y-2 text-sm text-coffee-900/60">
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-coffee-600" /> Demo accounts included
                </span>
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-coffee-600" /> No API key required (fallback)
                </span>
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-coffee-600" /> Tamil and English input
                </span>
              </div>
            </motion.div>

            <motion.div
              initial={{ opacity: 0, scale: 0.97 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.7, delay: 0.12 }}
              className="relative"
            >
              <div className="rounded-3xl border border-coffee-200/20 bg-white/70 p-6 shadow-card">
                <div className="flex items-center justify-between gap-3">
                  <Badge tone="coffee">
                    <MapPin className="mr-1 h-3 w-3" /> Live workflow demo
                  </Badge>
                  <Badge tone="gold">Demo data</Badge>
                </div>
                <div className="mt-4 flex flex-col items-center rounded-2xl bg-coffee-900 px-4 py-6 text-ivory">
                  <AiOrb state="idle" size={128} />
                  <p className="mt-3 font-display text-lg font-semibold">One request, verified outcome</p>
                  <p className="max-w-xs text-center text-xs text-ivory/55">
                    The assistant uses real backend tools, persists the conversation and shows every tool attempt.
                  </p>
                </div>
                <div className="mt-4 space-y-2">
                  {workflow.map(([who, text, Icon]) => {
                    const Item = Icon as typeof UserRound;
                    return (
                      <div key={who} className="flex items-start gap-3 rounded-xl border border-coffee-200/15 bg-ivory-50 px-3 py-2.5">
                        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-coffee-700/10 text-coffee-700">
                          <Item className="h-4 w-4" />
                        </span>
                        <span>
                          <span className="block text-xs font-semibold">{who}</span>
                          <span className="block text-xs text-coffee-900/65">{text}</span>
                        </span>
                      </div>
                    );
                  })}
                </div>
                <p className="mt-4 text-[11px] leading-relaxed text-coffee-900/45">
                  Illustrative flow. Demo records are labelled; no official endorsement or real operational claim is made.
                </p>
              </div>
            </motion.div>
          </div>
        </section>

        <section id="about" className="mx-auto max-w-7xl px-5 py-14">
          <div className="rounded-3xl border border-coffee-200/20 bg-white p-6 sm:p-10">
            <div className="grid gap-8 lg:grid-cols-[1.1fr_0.9fr]">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.18em] text-gold-600">About Luminexus</p>
                <h2 className="mt-2 font-display text-3xl font-semibold sm:text-4xl">One municipal workflow, three role-specific assistants.</h2>
                <p className="mt-4 leading-relaxed text-coffee-900/70">
                  Luminexus AI is an AI-assisted streetlight management and municipal automation platform
                  prepared for the Pudukkottai pilot. Citizens report faults in natural language; employees
                  manage assigned work and evidence; municipal officials verify, decide and review. All three
                  assistants share the same backend tools and authorization rules.
                </p>
                <p className="mt-3 leading-relaxed text-coffee-900/70">
                  The system deliberately does not track attendance, treat a photo as proof, or let the model
                  make an autonomous municipal decision. Consequential actions require the authorized role and,
                  where specified, explicit human confirmation.
                </p>
              </div>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-1">
                {[
                  ["Role-scoped tools", "Each assistant sees only the tools its role may use; the server re-authorizes every call."],
                  ["Persistent conversations", "History and tool executions are stored server-side and restored after reload."],
                  ["Fallback mode", "When Gemini is unavailable, a deterministic tool-driven fallback keeps the workflow working and is labelled."],
                  ["Human approval", "Verification, leave decisions and leave-email sending require explicit confirmation."],
                ].map(([title, text]) => (
                  <div key={title} className="rounded-2xl border border-coffee-200/15 bg-ivory-50 p-4">
                    <p className="font-display font-semibold text-coffee-900">{title}</p>
                    <p className="mt-1 text-sm text-coffee-900/65">{text}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        <section id="problem" className="bg-coffee-900 py-14 text-ivory">
          <div className="mx-auto max-w-7xl px-5">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-gold-300">The problem</p>
            <h2 className="mt-2 max-w-3xl font-display text-3xl font-semibold sm:text-4xl">
              Dark streets and fragmented handoffs are harder to fix than the reports themselves.
            </h2>
            <div className="mt-7 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {problems.map((item, index) => (
                <motion.div
                  key={item.title}
                  initial="hidden"
                  whileInView="show"
                  viewport={{ once: true }}
                  variants={fadeUp}
                  transition={{ delay: index * 0.05 }}
                  className="rounded-2xl border border-ivory/10 bg-coffee-800/60 p-5"
                >
                  <item.icon className="h-6 w-6 text-gold-300" />
                  <h3 className="mt-3 font-display text-lg font-semibold">{item.title}</h3>
                  <p className="mt-1 text-sm text-ivory/60">{item.text}</p>
                </motion.div>
              ))}
            </div>
          </div>
        </section>

        <section id="how" className="mx-auto max-w-7xl px-5 py-14">
          <div className="rounded-3xl border border-coffee-200/20 bg-white p-6 sm:p-10">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-gold-600">How it works</p>
            <h2 className="mt-2 font-display text-3xl font-semibold sm:text-4xl">From plain-language report to verified closure.</h2>
            <ol className="mt-7 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {steps.map((step, index) => (
                <li key={step} className="rounded-2xl border border-coffee-200/15 bg-ivory-50 p-4">
                  <span className="flex h-7 w-7 items-center justify-center rounded-full bg-coffee-700 text-sm font-semibold text-ivory">
                    {index + 1}
                  </span>
                  <p className="mt-3 text-sm text-coffee-900/70">{step}</p>
                </li>
              ))}
            </ol>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link to="/register">
                <Button>Try the citizen portal <ArrowRight className="h-4 w-4" /></Button>
              </Link>
              <Link to="/login">
                <Button variant="outline">Sign in to operations</Button>
              </Link>
            </div>
          </div>
        </section>

        <section id="roles" className="mx-auto max-w-7xl px-5 py-14">
          <div className="text-center">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-gold-600">One shared engine</p>
            <h2 className="mt-2 font-display text-3xl font-semibold sm:text-4xl">Three assistants. Distinct workflows. Same safety boundary.</h2>
          </div>
          <div className="mt-7 grid gap-4 lg:grid-cols-3">
            {roles.map((role, index) => (
              <motion.div
                key={role.title}
                initial="hidden"
                whileInView="show"
                viewport={{ once: true }}
                variants={fadeUp}
                transition={{ delay: index * 0.06 }}
                className="rounded-2xl border border-coffee-200/20 bg-white p-5"
              >
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-coffee-700/10 text-coffee-700">
                  <role.icon className="h-5 w-5" />
                </span>
                <h3 className="mt-3 font-display text-xl font-semibold">{role.title}</h3>
                <p className="mt-1 text-sm text-coffee-900/65">{role.text}</p>
                <ul className="mt-3 space-y-1.5 text-xs text-coffee-900/60">
                  {role.bullets.map((bullet) => (
                    <li key={bullet} className="flex gap-2">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-coffee-600" /> {bullet}
                    </li>
                  ))}
                </ul>
              </motion.div>
            ))}
          </div>
        </section>

        <section id="map" className="bg-coffee-900 py-14 text-ivory">
          <div className="mx-auto max-w-7xl px-5">
            <div className="grid gap-6 lg:grid-cols-[1.1fr_0.9fr]">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.18em] text-gold-300">Interactive map preview</p>
                <h2 className="mt-2 font-display text-3xl font-semibold sm:text-4xl">Pudukkottai assets, with data status visible.</h2>
                <p className="mt-3 max-w-xl text-sm text-ivory/65">
                  The municipal dashboard uses a Leaflet map centered on the pilot area. Markers show status,
                  data quality, verification state and demo provenance. The map is illustrative in this
                  preview; live markers appear after the bundled Pudukkottai demo dataset is imported in Data
                  Import.
                </p>
                <div className="mt-5 grid gap-3 sm:grid-cols-3">
                  {[
                    ["Working / verified", "Green", "bg-emerald-500"],
                    ["Faulty / maintenance", "Amber / red", "bg-amber-400"],
                    ["Imported demo / pending", "Muted gold", "bg-gold-400"],
                  ].map(([label, tone, color]) => (
                    <div key={label} className="flex items-center gap-2 rounded-xl border border-ivory/10 bg-coffee-800/50 px-3 py-2 text-xs">
                      <span className={`h-2.5 w-2.5 rounded-full ${color}`} />
                      <span>{label}</span>
                      <span className="ml-auto text-ivory/35">{tone}</span>
                    </div>
                  ))}
                </div>
              </div>
              <div className="relative overflow-hidden rounded-2xl border border-ivory/15 bg-[#2b1d16]">
                <div className="absolute inset-0 opacity-30" style={{ backgroundImage: "linear-gradient(rgba(247,243,236,0.16) 1px, transparent 1px), linear-gradient(90deg, rgba(247,243,236,0.16) 1px, transparent 1px)", backgroundSize: "28px 28px" }} />
                <div className="absolute left-1/2 top-1/2 h-64 w-64 -translate-x-1/2 -translate-y-1/2 rounded-full border border-gold-300/20" />
                <div className="absolute left-1/2 top-1/2 h-96 w-96 -translate-x-1/2 -translate-y-1/2 rounded-full border border-ivory/10" />
                <div className="absolute left-1/2 top-1/2 flex -translate-x-1/2 -translate-y-1/2 flex-col items-center">
                  <MapPin className="h-8 w-8 text-gold-300" />
                  <p className="text-xs font-semibold text-ivory">Pudukkottai pilot</p>
                </div>
                {[
                  ["18%", "22%", "Demo faulty"],
                  ["72%", "28%", "Demo working"],
                  ["58%", "68%", "Imported demo / pending"],
                  ["34%", "74%", "Demo maintenance"],
                ].map(([left, top, label]) => (
                  <div
                    key={label}
                    className="absolute flex items-center gap-1.5 rounded-full border border-ivory/20 bg-espresso/80 px-2 py-1 text-[10px] text-ivory/80"
                    style={{ left: `${left}`, top: `${top}` }}
                  >
                    <span className="h-1.5 w-1.5 rounded-full bg-gold-300" /> {label}
                  </div>
                ))}
                <div className="absolute bottom-3 left-3 right-3 rounded-xl bg-espresso/85 px-3 py-2 text-[11px] text-ivory/65">
                  Illustrative preview. Demo data is not an official municipal record.
                </div>
              </div>
            </div>
          </div>
        </section>

        <section id="automation" className="mx-auto max-w-7xl px-5 py-14">
          <div className="grid gap-6 lg:grid-cols-[0.9fr_1.1fr]">
            <div className="rounded-3xl border border-coffee-200/20 bg-white p-6 sm:p-8">
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-gold-600">AI automation</p>
              <h2 className="mt-2 font-display text-3xl font-semibold">Tool-backed actions, not invented answers.</h2>
              <ul className="mt-4 space-y-3 text-sm text-coffee-900/70">
                {[
                  ["Role-filtered tools", "Citizens, employees and municipal officials receive different tool declarations; the server re-authorizes every call."],
                  ["Persistent tool traces", "Every attempt is recorded, including forbidden calls and errors."],
                  ["Approval gates", "Verification, leave decisions and leave-email sending require explicit confirmation."],
                  ["Transparent fallback", "Without Gemini, a deterministic fallback uses the same tools and is clearly labelled."],
                  ["No attendance tracking", "The platform deliberately excludes attendance and keeps completion dependent on verification."],
                ].map(([title, text]) => (
                  <li key={title} className="flex gap-3 rounded-xl bg-ivory-50 p-3">
                    <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-gold-600" />
                    <span><span className="font-semibold">{title}.</span> {text}</span>
                  </li>
                ))}
              </ul>
            </div>
            <div className="rounded-3xl border border-coffee-200/20 bg-coffee-900 p-6 text-ivory sm:p-8">
              <div className="flex items-center gap-2">
                <Volume2 className="h-5 w-5 text-gold-300" />
                <h3 className="font-display text-xl font-semibold">Voice and accessibility</h3>
              </div>
              <p className="mt-3 text-sm text-ivory/65">
                Speech-to-text and text-to-speech use browser capabilities where available, with a text
                alternative and clear error handling. Voice recognition follows the selected language where
                supported. Unsupported or blocked services are never claimed to work.
              </p>
              <div className="mt-5 grid gap-3 sm:grid-cols-2">
                {["Microphone input", "Text-to-speech", "Stop speaking", "Conversation history", "Loading and error states", "English / Tamil / Hindi setting"].map((item) => (
                  <div key={item} className="flex items-center gap-2 rounded-xl border border-ivory/10 bg-coffee-800/50 px-3 py-2 text-xs">
                    <CheckCircle2 className="h-3.5 w-3.5 text-gold-300" /> {item}
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        <section id="data" className="border-y border-coffee-200/20 bg-ivory-50 py-14">
          <div className="mx-auto max-w-7xl px-5">
            <div className="grid gap-6 lg:grid-cols-[1.1fr_0.9fr]">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.18em] text-gold-600">Dataset transparency</p>
                <h2 className="mt-2 font-display text-3xl font-semibold">Official, imported and demonstration records stay distinct.</h2>
                <p className="mt-3 max-w-2xl text-sm leading-relaxed text-coffee-900/70">
                  The bundled Pudukkottai demo dataset is synthetic demonstration data, not an official
                  municipal release. The public data source checked during research was unavailable (404) and
                  the referenced procurement is layer creation, not a data release. Administrators can inspect
                  imports, previews, validation counts, provenance and rollbacks in the Data Import module.
                </p>
                <div className="mt-4 flex flex-wrap gap-2">
                  <Badge tone="gold"><Database className="mr-1 h-3 w-3" /> Import provenance</Badge>
                  <Badge tone="coffee"><FileJson className="mr-1 h-3 w-3" /> CSV / XLSX / GeoJSON</Badge>
                  <Badge tone="slate"><ShieldCheck className="mr-1 h-3 w-3" /> Validation and rollback</Badge>
                </div>
              </div>
              <div className="rounded-2xl border border-coffee-200/20 bg-white p-5">
                <div className="flex items-center justify-between">
                  <p className="font-display font-semibold">Demo dataset status</p>
                  <Badge tone="gold">Synthetic</Badge>
                </div>
                <dl className="mt-4 space-y-2 text-sm">
                  <div className="flex justify-between gap-4"><dt className="text-coffee-900/60">Bundled rows</dt><dd>36 demonstration records</dd></div>
                  <div className="flex justify-between gap-4"><dt className="text-coffee-900/60">Official source</dt><dd>Unavailable at research time</dd></div>
                  <div className="flex justify-between gap-4"><dt className="text-coffee-900/60">Verification</dt><dd>Municipal review required</dd></div>
                  <div className="flex justify-between gap-4"><dt className="text-coffee-900/60">Use</dt><dd>Demo and development only</dd></div>
                </dl>
                <Link to="/register">
                  <Button variant="outline" className="mt-4 w-full">Explore the platform</Button>
                </Link>
              </div>
            </div>
          </div>
        </section>

        <section id="impact" className="mx-auto max-w-7xl px-5 py-14">
          <div className="rounded-3xl border border-coffee-200/20 bg-white p-6 sm:p-10">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-gold-600">Project impact</p>
            <h2 className="mt-2 font-display text-3xl font-semibold">A clearer path from report to accountable repair.</h2>
            <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {[
                ["Faster routing", "Eligibility, distance, skills, workload and rejection history guide assignment."],
                ["Fewer duplicate reports", "Duplicate checks are scoped to the reporting citizen and the asset."],
                ["Evidence with oversight", "Photos are recorded, but municipal verification remains mandatory."],
                ["Accountable audit", "Consequential actions and tool attempts are logged for review."],
              ].map(([title, text]) => (
                <div key={title} className="rounded-2xl border border-coffee-200/15 bg-ivory-50 p-4">
                  <PieChart className="h-5 w-5 text-coffee-600" />
                  <h3 className="mt-2 font-display font-semibold">{title}</h3>
                  <p className="mt-1 text-sm text-coffee-900/65">{text}</p>
                </div>
              ))}
            </div>
            <p className="mt-4 text-xs text-coffee-900/45">
              No fabricated impact statistics or government endorsements are shown. Results depend on the
              seeded demonstration data and real deployment data.
            </p>
          </div>
        </section>

        <section id="demo" className="mx-auto max-w-7xl px-5 py-14">
          <div className="rounded-3xl border border-coffee-200/20 bg-coffee-900 p-6 text-ivory sm:p-8">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.18em] text-gold-300">Demo accounts</p>
                <h2 className="mt-1 font-display text-2xl font-semibold sm:text-3xl">Try the three role-specific assistants.</h2>
                <p className="mt-1 text-sm text-ivory/60">Password for every account: <code className="rounded bg-ivory/10 px-2 py-0.5 text-gold-200">Demo@1234</code></p>
              </div>
              <Link to="/login">
                <Button>Sign in as demo user <ArrowRight className="h-4 w-4" /></Button>
              </Link>
            </div>
            <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {accounts.map(([role, email, Icon]) => (
                <div key={email} className="flex items-center gap-3 rounded-xl border border-ivory/10 bg-coffee-800/50 px-4 py-3">
                  <Icon className="h-5 w-5 shrink-0 text-gold-300" />
                  <div className="min-w-0">
                    <p className="text-[10px] uppercase tracking-wide text-ivory/40">{role}</p>
                    <p className="truncate text-sm text-ivory">{email}</p>
                  </div>
                </div>
              ))}
            </div>
            <p className="mt-4 text-[11px] text-ivory/40">
              Demo accounts are for the hackathon demonstration. SMTP is disabled, so leave emails are recorded as skipped rather than sent.
            </p>
          </div>
        </section>
      </main>

      <footer className="border-t border-coffee-200/20 bg-ivory-50 px-5 py-8">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 text-sm text-coffee-900/60 sm:flex-row sm:items-center sm:justify-between">
          <p>
            <span className="font-display font-semibold text-coffee-900">Luminexus AI</span> · Pudukkottai pilot
            demonstration · Demo data is labelled.
          </p>
          <p>
            Not an official municipal operation. Live Gemini and SMTP remain unverified unless explicitly configured.
          </p>
        </div>
      </footer>
    </div>
  );
}
