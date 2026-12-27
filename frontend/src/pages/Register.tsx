import { useState } from "react";
import { ArrowLeft, Building2, Loader2, UserRound, Wrench, Zap } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { api, apiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { useSettings } from "../settings/SettingsContext";
import { AiOrb } from "../components/AiOrb";
import { Button, Card } from "../components/ui";

type Role = "citizen" | "employee" | "municipal";

const roles: { role: Role; label: string; icon: typeof UserRound; description: string }[] = [
  { role: "citizen", label: "Citizen", icon: UserRound, description: "Report faults and track complaints" },
  { role: "employee", label: "Employee", icon: Wrench, description: "Maintenance assignments and leave" },
  { role: "municipal", label: "Municipal", icon: Building2, description: "Verification, analytics and audit" },
];

export function Register() {
  const navigate = useNavigate();
  const { setSession } = useAuth();
  const { t } = useSettings();
  const [role, setRole] = useState<Role>("citizen");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState("");
  const [district, setDistrict] = useState("");
  const [language, setLanguage] = useState("en");
  const [serviceArea, setServiceArea] = useState("Central Ward");
  const [skills, setSkills] = useState("electrical");
  const [jurisdiction, setJurisdiction] = useState("Municipal Corporation");
  const [title, setTitle] = useState("Municipal Officer");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    if (fullName.trim().length < 2 || !email.includes("@") || password.length < 6) {
      setError("Enter your full name, a valid email and a password of at least 6 characters.");
      return;
    }
    setLoading(true);
    try {
      const payload: Record<string, unknown> = { email, password, full_name: fullName, role, language };
      if (role === "citizen") {
        payload.phone = phone;
        payload.address = address;
        payload.district = district;
      }
      if (role === "employee") {
        payload.service_area = serviceArea;
        payload.skills = skills.split(",").map((skill) => skill.trim()).filter(Boolean);
      }
      if (role === "municipal") {
        payload.jurisdiction = jurisdiction;
        payload.title = title;
      }
      const { data } = await api.post<{ access_token: string; user: import("../types").Me }>("/auth/register", payload);
      setSession(data.access_token, data.user);
      navigate(
        role === "citizen" ? "/citizen" : role === "employee" ? "/employee/tasks" : "/municipal",
        { replace: true },
      );
    } catch (err) {
      setError(apiError(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-ivory-100 text-espresso lg:grid lg:grid-cols-[0.85fr_1.15fr]">
      <aside className="relative hidden overflow-hidden bg-coffee-900 p-10 text-ivory lg:flex lg:flex-col lg:justify-between">
        <div className="pointer-events-none absolute -right-16 top-10 h-80 w-80 rounded-full bg-gold-400/20 blur-3xl" />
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
          <AiOrb state="idle" size={132} />
          <h1 className="mt-5 max-w-sm font-display text-3xl font-semibold leading-tight">
            Create a role-scoped portal for your municipality workflow.
          </h1>
          <p className="mt-3 text-sm leading-relaxed text-ivory/60">
            Choose citizen, maintenance employee or municipal authority. The backend enforces the
            corresponding permissions; registration cannot escalate a role.
          </p>
        </div>
        <p className="relative text-xs text-ivory/40">
          Demo mode · seeded data is labelled · not an official municipal operation
        </p>
      </aside>

      <div className="flex items-center justify-center px-4 py-10">
        <div className="w-full max-w-2xl">
          <Link to="/" className="mb-5 inline-flex items-center gap-1 text-sm text-coffee-800/60 hover:text-coffee-900">
            <ArrowLeft className="h-4 w-4" /> Back to home
          </Link>
          <Card tone="ivory" className="p-6 shadow-card">
            <h1 className="font-display text-2xl font-semibold">{t("auth.createAccount")}</h1>
            <p className="mt-1 text-sm text-coffee-900/55">Choose the portal that matches your role.</p>

            <div className="mt-5 grid gap-3 sm:grid-cols-3">
              {roles.map((option) => (
                <button
                  key={option.role}
                  type="button"
                  onClick={() => setRole(option.role)}
                  className={`rounded-xl border p-3 text-left transition ${
                    role === option.role
                      ? "border-coffee-500 bg-coffee-700/10"
                      : "border-coffee-200/20 bg-ivory-50 hover:border-coffee-400/50"
                  }`}
                >
                  <option.icon className={`h-5 w-5 ${role === option.role ? "text-coffee-700" : "text-coffee-900/40"}`} />
                  <p className="mt-2 text-sm font-semibold">{option.label}</p>
                  <p className="text-xs text-coffee-900/55">{option.description}</p>
                </button>
              ))}
            </div>

            <form onSubmit={submit} className="mt-5 grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-sm font-medium text-coffee-900/75" htmlFor="full_name">
                  Full name
                </label>
                <input
                  id="full_name"
                  value={fullName}
                  onChange={(event) => setFullName(event.target.value)}
                  required
                  minLength={2}
                  className="input-soft w-full rounded-xl px-3 py-2.5 text-sm"
                  placeholder="Asha Kumar"
                />
              </div>
              <div>
                <label className="mb-1 block text-sm font-medium text-coffee-900/75" htmlFor="email">
                  Email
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
                  Password
                </label>
                <input
                  id="password"
                  type="password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                  minLength={6}
                  className="input-soft w-full rounded-xl px-3 py-2.5 text-sm"
                  placeholder="At least 6 characters"
                />
              </div>
              <div>
                <label className="mb-1 block text-sm font-medium text-coffee-900/75" htmlFor="language">
                  Language
                </label>
                <select
                  id="language"
                  value={language}
                  onChange={(event) => setLanguage(event.target.value)}
                  className="input-soft w-full rounded-xl px-3 py-2.5 text-sm"
                >
                  <option value="en">English</option>
                  <option value="ta">Tamil</option>
                  <option value="hi">Hindi</option>
                </select>
              </div>

              {role === "citizen" ? (
                <>
                  <div>
                    <label className="mb-1 block text-sm font-medium text-coffee-900/75" htmlFor="phone">
                      Phone
                    </label>
                    <input
                      id="phone"
                      value={phone}
                      onChange={(event) => setPhone(event.target.value)}
                      className="input-soft w-full rounded-xl px-3 py-2.5 text-sm"
                      placeholder="Mobile number"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-sm font-medium text-coffee-900/75" htmlFor="district">
                      District
                    </label>
                    <input
                      id="district"
                      value={district}
                      onChange={(event) => setDistrict(event.target.value)}
                      className="input-soft w-full rounded-xl px-3 py-2.5 text-sm"
                      placeholder="Pudukkottai"
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <label className="mb-1 block text-sm font-medium text-coffee-900/75" htmlFor="address">
                      Address
                    </label>
                    <input
                      id="address"
                      value={address}
                      onChange={(event) => setAddress(event.target.value)}
                      className="input-soft w-full rounded-xl px-3 py-2.5 text-sm"
                      placeholder="Street, ward, locality"
                    />
                  </div>
                </>
              ) : null}

              {role === "employee" ? (
                <>
                  <div>
                    <label className="mb-1 block text-sm font-medium text-coffee-900/75" htmlFor="serviceArea">
                      Service area
                    </label>
                    <input
                      id="serviceArea"
                      value={serviceArea}
                      onChange={(event) => setServiceArea(event.target.value)}
                      className="input-soft w-full rounded-xl px-3 py-2.5 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-sm font-medium text-coffee-900/75" htmlFor="skills">
                      Skills (comma-separated)
                    </label>
                    <input
                      id="skills"
                      value={skills}
                      onChange={(event) => setSkills(event.target.value)}
                      className="input-soft w-full rounded-xl px-3 py-2.5 text-sm"
                      placeholder="electrical, solar"
                    />
                  </div>
                </>
              ) : null}

              {role === "municipal" ? (
                <>
                  <div>
                    <label className="mb-1 block text-sm font-medium text-coffee-900/75" htmlFor="jurisdiction">
                      Jurisdiction
                    </label>
                    <input
                      id="jurisdiction"
                      value={jurisdiction}
                      onChange={(event) => setJurisdiction(event.target.value)}
                      className="input-soft w-full rounded-xl px-3 py-2.5 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-sm font-medium text-coffee-900/75" htmlFor="title">
                      Title
                    </label>
                    <input
                      id="title"
                      value={title}
                      onChange={(event) => setTitle(event.target.value)}
                      className="input-soft w-full rounded-xl px-3 py-2.5 text-sm"
                    />
                  </div>
                </>
              ) : null}

              {error ? (
                <p className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700 sm:col-span-2">{error}</p>
              ) : null}

              <div className="sm:col-span-2">
                <Button type="submit" size="lg" className="w-full" disabled={loading}>
                  {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <>Create account</>}
                </Button>
              </div>
            </form>

            <p className="mt-5 text-center text-sm text-coffee-900/60">
              Already registered?{" "}
              <Link to="/login" className="font-medium text-coffee-800 hover:text-coffee-900">
                Sign in
              </Link>
            </p>
            <p className="mt-3 text-center text-[11px] text-coffee-900/40">
              {t("common.demo")} Authentication and authorization are enforced by the backend.
            </p>
          </Card>
        </div>
      </div>
    </div>
  );
}
