import { useState } from "react";
import { Bell, Languages, LayoutTemplate, Mic, UserRound, Volume2 } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { useSettings, type Language, type Theme } from "../settings/SettingsContext";
import { Button, Card, CardTitle, PageHeader, Toggle } from "../components/ui";

const languages: { value: Language; label: string; native: string }[] = [
  { value: "en", label: "English", native: "English" },
  { value: "ta", label: "Tamil", native: "தமிழ்" },
  { value: "hi", label: "Hindi", native: "हिन्दी" },
];

const themes: { value: Theme; label: string; icon: typeof LayoutTemplate }[] = [
  { value: "dark", label: "Espresso dark", icon: LayoutTemplate },
  { value: "light", label: "Ivory light", icon: LayoutTemplate },
];

export function Settings() {
  const { user } = useAuth();
  const { settings, t, update, setLanguage, setTheme } = useSettings();
  const [saved, setSaved] = useState(false);

  const patch = (next: Partial<typeof settings>) => {
    update(next);
    setSaved(true);
    window.setTimeout(() => setSaved(false), 1600);
  };

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader
        eyebrow="Account"
        title="Settings"
        description="Personalize language, theme, notifications and voice. These preferences are stored in this browser and do not alter official records."
      />

      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardTitle action={<UserRound className="h-5 w-5 text-gold-300" />}>
          {t("settings.profile")}
        </CardTitle>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-sm font-medium text-ivory/75">
              {t("settings.profileName")}
              <input
                value={settings.profileName}
                onChange={(event) => patch({ profileName: event.target.value })}
                className="input-soft mt-1 w-full rounded-xl px-3 py-2 text-sm"
                placeholder={user?.full_name ?? "Your name"}
              />
            </label>
            <label className="block text-sm font-medium text-ivory/75">
              {t("settings.profilePhone")}
              <input
                value={settings.profilePhone}
                onChange={(event) => patch({ profilePhone: event.target.value })}
                className="input-soft mt-1 w-full rounded-xl px-3 py-2 text-sm"
                placeholder="Mobile number"
              />
            </label>
            <label className="block text-sm font-medium text-ivory/75 sm:col-span-2">
              {t("settings.contactEmail")}
              <input
                type="email"
                value={settings.contactEmail}
                onChange={(event) => patch({ contactEmail: event.target.value })}
                className="input-soft mt-1 w-full rounded-xl px-3 py-2 text-sm"
                placeholder="name@example.com"
              />
            </label>
          </div>
          <div className="mt-4 rounded-xl border border-coffee-200/15 bg-coffee-950/40 p-3 text-xs text-ivory/55">
            Signed in as <span className="font-medium text-ivory">{user?.full_name}</span> ·{" "}
            <span className="font-medium text-ivory">{user?.email}</span> · {user?.role}
          </div>
        </Card>

        <Card>
          <CardTitle action={<Bell className="h-5 w-5 text-gold-300" />}>
          {t("settings.notifications")}
        </CardTitle>
          <Toggle
            label={t("settings.emailNotifications")}
            checked={settings.notifications.email}
            onChange={(value) => patch({ notifications: { ...settings.notifications, email: value } })}
          />
          <Toggle
            label={t("settings.pushNotifications")}
            checked={settings.notifications.push}
            onChange={(value) => patch({ notifications: { ...settings.notifications, push: value } })}
          />
          <p className="mt-2 text-xs text-ivory/40">
            Email delivery remains controlled by the server and SMTP configuration. Preferences do not send mail.
          </p>
        </Card>
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-3">
        <Card>
          <CardTitle action={<Languages className="h-5 w-5 text-gold-300" />}>
          {t("settings.language")}
        </CardTitle>
          <div className="grid gap-2">
            {languages.map((item) => (
              <button
                key={item.value}
                type="button"
                onClick={() => setLanguage(item.value)}
                className={`flex items-center justify-between rounded-xl border px-3 py-2.5 text-left transition ${
                  settings.language === item.value
                    ? "border-coffee-500 bg-coffee-700/20 text-ivory"
                    : "border-coffee-200/10 hover:border-coffee-400/40 text-ivory/70"
                }`}
              >
                <span className="text-sm font-medium">{item.label}</span>
                <span className="text-xs opacity-60">{item.native}</span>
              </button>
            ))}
          </div>
          <p className="mt-3 text-xs text-ivory/40">
            Voice recognition and speech synthesis follow the selected language where the browser/provider supports it.
          </p>
        </Card>

        <Card>
          <CardTitle action={<LayoutTemplate className="h-5 w-5 text-gold-300" />}>
          {t("settings.theme")}
        </CardTitle>
          <div className="grid gap-2">
            {themes.map((item) => (
              <button
                key={item.value}
                type="button"
                onClick={() => setTheme(item.value)}
                className={`flex items-center justify-between rounded-xl border px-3 py-2.5 text-left transition ${
                  settings.theme === item.value
                    ? "border-coffee-500 bg-coffee-700/20 text-ivory"
                    : "border-coffee-200/10 hover:border-coffee-400/40 text-ivory/70"
                }`}
              >
                <span className="text-sm font-medium">{item.label}</span>
                <item.icon className="h-4 w-4 opacity-60" />
              </button>
            ))}
          </div>
          <p className="mt-3 text-xs text-ivory/40">
            The espresso dashboards remain readable in both themes; ivory light is applied to the shell and new light surfaces.
          </p>
        </Card>

        <Card>
          <CardTitle action={<Mic className="h-5 w-5 text-gold-300" />}>
          {t("settings.voice")}
        </CardTitle>
          <Toggle
            label={t("settings.speech")}
            description="Read assistant replies aloud with the browser voice."
            checked={settings.voice.speech}
            onChange={(value) => patch({ voice: { ...settings.voice, speech: value } })}
          />
          <label className="mt-2 block text-xs font-medium text-ivory/60">
            {t("settings.rate")} · {settings.voice.rate.toFixed(2)}
            <input
              type="range"
              min="0.5"
              max="1.5"
              step="0.05"
              value={settings.voice.rate}
              onChange={(event) => patch({ voice: { ...settings.voice, rate: Number(event.target.value) } })}
              className="mt-2 w-full accent-[#68452f]"
            />
          </label>
          <div className="mt-3 flex items-center gap-2 rounded-xl bg-coffee-950/40 p-3 text-xs text-ivory/55">
            <Volume2 className="h-4 w-4 shrink-0 text-gold-300" />
            Voice is optional. Typing and text remain fully available when speech is blocked or unsupported.
          </div>
        </Card>
      </div>

      <div className="mt-5 flex flex-wrap items-center gap-3">
        <Button onClick={() => setSaved(true)}>
          {saved ? t("common.saved") : t("common.save")}
        </Button>
        <span className="text-xs text-ivory/40">{t("settings.saveNote")}</span>
      </div>
    </div>
  );
}
