import { useState } from "react";
import { ArrowLeft, Eye, EyeOff, Loader2, LockKeyhole, Sparkles, Zap } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { apiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { useSettings } from "../settings/SettingsContext";
import { AiOrb } from "../components/AiOrb";
import { Button, Card } from "../components/ui";

const DEMO = [
  { role: "citizen", email: "citizen@luminexus.demo", label: "Citizen" },
  { role: "employee", email: "employee.arun@luminexus.demo", label: "Employee" },
  { role: "municipal", email: "officer@luminexus.gov.in", label: "Municipal" },
];

export function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const { t } = useSettings();
  const [email, setEmail] = useState("citizen@luminexus.demo");
  const [password, setPassword] = useState("Demo@1234");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    if (!email.trim() || password.length < 6) {
      setError("Enter a valid email and a password of at least 6 characters.");
      return;
    }
    setLoading(true);
    try {
      await login(email, password);
      const user = JSON.parse(localStorage.getItem("luminexus_user") ?? "null") as
        | { role?: string }
        | null;
      navigate(
        user?.role === "citizen" ? "/citizen" : user?.role === "employee" ? "/employee/tasks" : "/municipal",
        { replace: true },
      );
    } catch (err) {
      setError(apiError(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-ivory-100 text-espresso lg:grid lg:grid-cols-[0.9fr_1.1fr]">
      <aside className="relative hidden overflow-hidden bg-coffee-900 p-10 text-ivory lg:flex lg:flex-col lg:justify-between">
        <div className="pointer-events-none absolute -left-20 top-10 h-80 w-80 rounded-full bg-gold-400/20 blur-3xl" />
        <div className="relative flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gold-400/20 text-gold-200">
            <Zap className="h-5 w-5" />
          </span>
          <span>
            <span className="block font-display text-lg font-semibold leading-tight">Luminexus AI</span>
            <span className="block text-xs text-ivory/50">Smarter streets. Brighter cities.</span>
          </span>
        </div>
        <div className="relative my-12">
          <AiOrb state="idle" size={150} />
          <h1 className="mt-6 max-w-md font-display text-4xl font-semibold leading-tight">
            One municipal workflow. Three role-specific assistants.
          </h1>
          <p className="mt-4 max-w-md text-sm leading-relaxed text-ivory/60">
            Sign in to report or track a fault, manage assigned maintenance work, or review operations
            with tool-backed, approval-aware assistance.
          </p>
          <div className="mt-6 space-y-2 text-sm text-ivory/65">
            <p className="flex gap-2"><LockKeyhole className="mt-0.5 h-4 w-4 shrink-0 text-gold-300" /> Server-side authentication and role authorization</p>
            <p className="flex gap-2"><Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-gold-300" /> Persistent conversations and tool activity</p>
            <p className="flex gap-2"><Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-gold-300" /> Explicit approval for consequential actions</p>
          </div>
        </div>
        <p className="relative text-xs text-ivory/40">
          Demo mode · seeded data is labelled · not an official municipal operation
        </p>
      </aside>

      <div className="flex items-center justify-center px-4 py-10">
        <div className="w-full max-w-md">
          <Link to="/" className="mb-5 inline-flex items-center gap-1 text-sm text-coffee-800/60 hover:text-coffee-900">
            <ArrowLeft className="h-4 w-4" /> Back to home
          </Link>
          <Card tone="ivory" className="p-6 shadow-card">
            <div className="mb-5 flex items-center gap-3">
              <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-coffee-700 text-ivory">
                <LockKeyhole className="h-5 w-5" />
              </span>
              <div>
                <h1 className="font-display text-2xl font-semibold">{t("auth.welcome")}</h1>
                <p className="text-sm text-coffee-900/55">Sign in to your Luminexus portal</p>
              </div>
            </div>

            <form onSubmit={submit} className="space-y-4">
              <div>
                <label className="mb-1 block text-sm font-medium text-coffee-900/75" htmlFor="email">
                  {t("auth.email")}
                </label>
                <input
                  id="email"
                  type="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  required
                  className="input-soft w-full rounded-xl px-3 py-2.5 text-sm"
                  placeholder="you@example.com"
                />
              </div>
              <div>
                <label className="mb-1 block text-sm font-medium text-coffee-900/75" htmlFor="password">
                  {t("auth.password")}
                </label>
                <div className="relative">
                  <input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    required
                    className="input-soft w-full rounded-xl px-3 py-2.5 pr-10 text-sm"
                    placeholder="••••••••"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((value) => !value)}
                    className="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg p-1 text-coffee-800/50 hover:text-coffee-900"
                    aria-label="Toggle password"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              {error ? <p className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</p> : null}

              <Button type="submit" size="lg" className="w-full" disabled={loading}>
                {loading ? <Spinner /> : <>{t("auth.signIn")}</>}
              </Button>
            </form>

            <div className="mt-5 rounded-xl border border-coffee-200/20 bg-ivory-50 p-3">
              <p className="mb-2 text-xs font-medium uppercase tracking-wide text-coffee-900/45">
                {t("auth.demoAccounts")} · {t("auth.demoPassword")}
              </p>
              <div className="flex flex-wrap gap-2">
                {DEMO.map((item) => (
                  <button
                    key={item.email}
                    type="button"
                    onClick={() => {
                      setEmail(item.email);
                      setPassword("Demo@1234");
                    }}
                    className="rounded-lg border border-coffee-200/30 px-2.5 py-1.5 text-xs text-coffee-900/70 transition hover:border-coffee-500 hover:text-coffee-900"
                  >
                    {item.label} · {item.email}
                  </button>
                ))}
              </div>
            </div>

            <p className="mt-5 text-center text-sm text-coffee-900/60">
              New citizen?{" "}
              <Link to="/register" className="font-medium text-coffee-800 hover:text-coffee-900">
                Create an account
              </Link>
            </p>
          </Card>
          <p className="mt-4 text-center text-xs text-coffee-900/40">
            Authentication is enforced server-side; frontend role selection never grants access.
          </p>
        </div>
      </div>
    </div>
  );
}

function Spinner() {
  return <Loader2 className="h-4 w-4 animate-spin" />;
}
