import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

export type Language = "en" | "ta" | "hi";
export type Theme = "light" | "dark";

export interface Settings {
  language: Language;
  theme: Theme;
  notifications: { email: boolean; push: boolean };
  voice: { speech: boolean; rate: number };
  profileName: string;
  profilePhone: string;
  contactEmail: string;
}

const STORAGE_KEY = "luminexus_settings";

const defaultSettings: Settings = {
  language: "en",
  theme: "dark",
  notifications: { email: true, push: true },
  voice: { speech: true, rate: 1 },
  profileName: "",
  profilePhone: "",
  contactEmail: "",
};

const dictionaries: Record<Language, Record<string, string>> = {
  en: {
    "app.name": "Luminexus AI",
    "app.tagline": "Smarter Streets. Brighter Cities.",
    "nav.dashboard": "Dashboard",
    "nav.report": "Report a fault",
    "nav.complaints": "My complaints",
    "nav.tasks": "My tasks",
    "nav.leave": "Leave requests",
    "nav.employees": "Employees",
    "nav.audit": "Audit log",
    "nav.dataImport": "Data import",
    "nav.settings": "Settings",
    "auth.signIn": "Sign in",
    "auth.logout": "Sign out",
    "auth.email": "Email",
    "auth.password": "Password",
    "auth.fullName": "Full name",
    "auth.phone": "Phone",
    "auth.address": "Address",
    "auth.district": "District",
    "auth.serviceArea": "Service area",
    "auth.skills": "Skills",
    "auth.jurisdiction": "Jurisdiction",
    "auth.title": "Title",
    "auth.createAccount": "Create your account",
    "auth.welcome": "Welcome back",
    "auth.demoPassword": "Demo password",
    "auth.demoAccounts": "Demo accounts",
    "common.cancel": "Cancel",
    "common.save": "Save",
    "common.saved": "Saved",
    "common.confirm": "Confirm",
    "common.back": "Back",
    "common.loading": "Loading…",
    "common.error": "Something went wrong. Please try again.",
    "common.demo": "Demo data is labelled and not an official municipal record.",
    "assistant.title": "Luminexus assistant",
    "assistant.placeholder": "Describe the issue or ask for status…",
    "assistant.listen": "Voice input",
    "assistant.stop": "Stop",
    "assistant.speak": "Read aloud",
    "assistant.stopSpeak": "Stop speaking",
    "assistant.send": "Send",
    "assistant.useLocation": "Use my location",
    "assistant.history": "Conversation history",
    "assistant.newChat": "New chat",
    "assistant.fallback": "Fallback mode · deterministic tool orchestration",
    "assistant.gemini": "Gemini · live",
    "assistant.confirm": "Human confirmation required",
    "assistant.approve": "Confirm approve",
    "assistant.reject": "Confirm reject",
    "assistant.sendEmail": "Confirm send",
    "assistant.idle": "Idle",
    "assistant.listening": "Listening",
    "assistant.processing": "Processing",
    "assistant.speaking": "Speaking",
    "assistant.error": "Needs attention",
    "settings.title": "Settings",
    "settings.language": "Language",
    "settings.theme": "Theme",
    "settings.notifications": "Notifications",
    "settings.voice": "Voice and speech",
    "settings.profile": "Profile and contact",
    "settings.english": "English",
    "settings.tamil": "Tamil",
    "settings.hindi": "Hindi",
    "settings.light": "Light",
    "settings.dark": "Dark",
    "settings.emailNotifications": "Email notifications",
    "settings.pushNotifications": "Push notifications",
    "settings.speech": "Text-to-speech responses",
    "settings.rate": "Speech rate",
    "settings.profileName": "Display name",
    "settings.profilePhone": "Phone number",
    "settings.contactEmail": "Contact email",
    "settings.saveNote": "Settings are stored in this browser. Official identifiers and database records are never changed.",
    "landing.brand": "Luminexus AI",
    "landing.slogan": "Smarter Streets. Brighter Cities.",
    "landing.getStarted": "Get started",
    "landing.explore": "Explore platform",
    "landing.signIn": "Sign in",
  },
  ta: {
    "app.name": "லூமினெக்ஸஸ் AI",
    "app.tagline": "ஸ்மார்டர் தெருக்கள். மிகவும் மிகவும் வெளிச்சமான நகரங்கள்.",
    "nav.dashboard": "டாஷ்போர்டு",
    "nav.report": "பாதிப்பைப் புகாரளிக்க",
    "nav.complaints": "என் புகார்கள்",
    "nav.tasks": "என் பணிகள்",
    "nav.leave": "விடுப்பு கோரிக்கைகள்",
    "nav.employees": "ஊழியர்கள்",
    "nav.audit": "தணிக்கும் பதிவு",
    "nav.dataImport": "தரவு இறக்கம்",
    "nav.settings": "அமைப்புகள்",
    "auth.signIn": "உள்நுழைவு",
    "auth.logout": "வெளியேறு",
    "auth.email": "மின்னஞ்சல்",
    "auth.password": "கடவுச்சொல்",
    "auth.fullName": "முழு பெயர்",
    "auth.phone": "தொலைபேசி",
    "auth.address": "முகவரி",
    "auth.district": "மாவட்டம்",
    "auth.serviceArea": "சேவை பகுதி",
    "auth.skills": "திறமைகள்",
    "auth.jurisdiction": "அதிகாரப்படுத்தப்பட்ட பகுதி",
    "auth.title": "পদம்",
    "auth.createAccount": "உங்கள் கணக்கைப் உருவாக்கவும்",
    "auth.welcome": "மீதம் வந்தவருக்கு வரவேற்கிறோம்",
    "auth.demoPassword": "டெம் கடவுச்சொல்",
    "auth.demoAccounts": "டெம் கணக்குகள்",
    "common.cancel": "ரத்து",
    "common.save": "சேமி",
    "common.saved": "சேமிக்கப்பட்டது",
    "common.confirm": "உறுதி செய்",
    "common.back": "பின்",
    "common.loading": "ஏற்றுகிறது…",
    "common.error": "யாரும் தவறு நடந்தது. மீண்டும் முயற்சி செய்யவும்.",
    "common.demo": "டெம் தரவு எண்ணிக்கையிடப்பட்டுள்ளது; அது அதிகாரப்பூர்வ மாநகர் பதிவு அல்ல.",
    "assistant.title": "லூமினெக்ஸஸ் உதவியாளர்",
    "assistant.placeholder": "சற்று பிரச்சனையை விவரிக்கவும் அல்லது நிலையைக் கேட்கவும்…",
    "assistant.listen": "குரல் உள்ளீடு",
    "assistant.stop": "நிற்க",
    "assistant.speak": "குரலில் படிக்க",
    "assistant.stopSpeak": "பேச்சை நிறுத்து",
    "assistant.send": "அனுப்ப",
    "assistant.useLocation": "என் இடத்தைப் பயன்படுத்து",
    "assistant.history": "உரையாடல் வரலாறு",
    "assistant.newChat": "புதிய உரையாடல்",
    "assistant.fallback": "ஃபால்பக் முறை · உறுதியான கருவி ஒருங்கிணைப்பு",
    "assistant.gemini": "Gemini · நேரடி",
    "assistant.confirm": "மனித உறுதி தேவை",
    "assistant.approve": "அனுமதிக்கவும் உறுதி செய்",
    "assistant.reject": "மறுப்பதற்கு உறுதி செய்",
    "assistant.sendEmail": "அனுப்புவதற்கு உறுதி செய்",
    "assistant.idle": "விடுபட்ட நிலை",
    "assistant.listening": "கேட்கிறது",
    "assistant.processing": "செயலாக்கம்",
    "assistant.speaking": "பேசுகிறது",
    "assistant.error": "கவனம் தேவை",
    "settings.title": "அமைப்புகள்",
    "settings.language": "மொழி",
    "settings.theme": "தீம்",
    "settings.notifications": "அறிவிப்புகள்",
    "settings.voice": "குரல் மற்றும் பேச்சு",
    "settings.profile": "ப्रोफ़ाइல் மற்றும் தொடர்பு",
    "settings.english": "ஆங்கிலம்",
    "settings.tamil": "தமிழ்",
    "settings.hindi": "இந்தி",
    "settings.light": "வெளிச்சம்",
    "settings.dark": "மங்கலான",
    "settings.emailNotifications": "மின்னஞ்சல் அறிவிப்புகள்",
    "settings.pushNotifications": "பஷ் அறிவிப்புகள்",
    "settings.speech": "உரையை குரலில் படிக்க",
    "settings.rate": "பேச்சு வேகம்",
    "settings.profileName": "காட்சிக்கான பெயர்",
    "settings.profilePhone": "தொலைபேசி எண்",
    "settings.contactEmail": "தொடர்பு மின்னஞ்சல்",
    "settings.saveNote": "அமைப்புகள் இந்தப் பிரோக்கம்ப்பட்டில் சேமிக்கப்படும். அதிகாரப்பூர்வ அடையாளங்கள் மற்றும் தரவுத்தளப் பதிவுகள் எப்படியும் மாறும்.",
    "landing.brand": "லூமினெக்ஸஸ் AI",
    "landing.slogan": "ஸ்மார்டர் தெருக்கள். மிகவும் மிகவும் வெளிச்சமான நகரங்கள்.",
    "landing.getStarted": "தொடங்குங்கள்",
    "landing.explore": "தளத்தை ஆராய்க",
    "landing.signIn": "உள்நுழைவு",
  },
  hi: {
    "app.name": "लुमिनेक्स AI",
    "app.tagline": "स्मार्ट स्ट्रीट्स। उज़बर शहर।",
    "nav.dashboard": "डैशबोर्ड",
    "nav.report": "फ़र्क़ रिपोर्ट करें",
    "nav.complaints": "मेरी शिकायतें",
    "nav.tasks": "मेरी कार्य",
    "nav.leave": "ले आवेदन",
    "nav.employees": "कर्मचारी",
    "nav.audit": "आडिट लॉग",
    "nav.dataImport": "डेटा आयात",
    "nav.settings": "सेटिंग",
    "auth.signIn": "साइन इन",
    "auth.logout": "साइन आउट",
    "auth.email": "ईमेल",
    "auth.password": "पासवर्ड",
    "auth.fullName": "पूरा नाम",
    "auth.phone": "फ़ोन",
    "auth.address": "पता",
    "auth.district": "ज़िला",
    "auth.serviceArea": "सेवा क्षेत्र",
    "auth.skills": "कौशल",
    "auth.jurisdiction": "अधिकार क्षेत्र",
    "auth.title": "पद",
    "auth.createAccount": "अपना खाता बनाएं",
    "auth.welcome": "वापसी पर स्वागत है",
    "auth.demoPassword": "Demo पासवर्ड",
    "auth.demoAccounts": "Demo खाते",
    "common.cancel": "रद्द करें",
    "common.save": "सहेजें",
    "common.saved": "सहेजा गया",
    "common.confirm": "पुष्टि करें",
    "common.back": "पीछे",
    "common.loading": "लोड हो रहा है…",
    "common.error": "कुछ गलत हुआ। कोशिश दोबारा करें।",
    "common.demo": "Demo डेटा चिह्नित है; यह आधिकारिक नगर पालतू रिकॉर्ड नहीं है।",
    "assistant.title": "लुमिनेक्स असिस्टेंट",
    "assistant.placeholder": "समस्या बताएं या स्थिति पूछें…",
    "assistant.listen": "वॉइस इनपुट",
    "assistant.stop": "रोकें",
    "assistant.speak": "बोलकर सुनाएं",
    "assistant.stopSpeak": "बोलना रोकें",
    "assistant.send": "भेजें",
    "assistant.useLocation": "मेरा स्थान उपयोग करें",
    "assistant.history": "संवाद इतिहास",
    "assistant.newChat": "नई चैट",
    "assistant.fallback": "फ़ॉलबैक मोड · नियति-आधारित टूल कार्यक्रम",
    "assistant.gemini": "Gemini · लाइव",
    "assistant.confirm": "मानव पुष्टि आवश्यक",
    "assistant.approve": "स्वीकृति पुष्टि करें",
    "assistant.reject": "अस्वीकृति पुष्टि करें",
    "assistant.sendEmail": "भेजने की पुष्टि करें",
    "assistant.idle": "विश्राम",
    "assistant.listening": "सुन रहा है",
    "assistant.processing": "प्रक्रिया",
    "assistant.speaking": "बोल रहा है",
    "assistant.error": "ध्यान चाहिए",
    "settings.title": "सेटिंग",
    "settings.language": "भाषा",
    "settings.theme": "थीम",
    "settings.notifications": "सूचनाएं",
    "settings.voice": "वॉइस और भाषण",
    "settings.profile": "प्रोफ़ाइल और संपर्क",
    "settings.english": "अंग्रेज़ी",
    "settings.tamil": "तमिल",
    "settings.hindi": "हिंदी",
    "settings.light": "लाइट",
    "settings.dark": "डार्क",
    "settings.emailNotifications": "ईमेल सूचनाएं",
    "settings.pushNotifications": "पुश सूचनाएं",
    "settings.speech": "उत्तरों को ध्वनि में पढ़ें",
    "settings.rate": "वॉइस स्पीड",
    "settings.profileName": "प्रदर्शन नाम",
    "settings.profilePhone": "फ़ोन नंबर",
    "settings.contactEmail": "संपर्क ईमेल",
    "settings.saveNote": "सेटिंग इस ब्राउज़र में सुरक्षित हैं। आधिकारिक पहचानकर्ता और डेटाबेस रिकॉर्ड कभी नहीं बदलते।",
    "landing.brand": "लुमिनेक्स AI",
    "landing.slogan": "स्मार्ट स्ट्रीट्स। उज़बर शहर।",
    "landing.getStarted": "शुरू करें",
    "landing.explore": "प्लेटफ़ॉर्म देखें",
    "landing.signIn": "साइन इन",
  },
};

const SettingsContext = createContext<{
  settings: Settings;
  t: (key: string, params?: Record<string, string | number>) => string;
  update: (patch: Partial<Settings>) => void;
  setLanguage: (language: Language) => void;
  setTheme: (theme: Theme) => void;
  voiceLang: string;
} | null>(null);

function readSettings(): Settings {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return defaultSettings;
    return { ...defaultSettings, ...(JSON.parse(raw) as Partial<Settings>) };
  } catch {
    return defaultSettings;
  }
}

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<Settings>(readSettings);

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
    document.documentElement.lang = settings.language === "ta" ? "ta" : settings.language === "hi" ? "hi" : "en";
    document.documentElement.classList.toggle("theme-light", settings.theme === "light");
  }, [settings]);

  const t = (key: string, params?: Record<string, string | number>) => {
    const dict = dictionaries[settings.language] ?? dictionaries.en;
    const template = dict[key] ?? dictionaries.en[key] ?? key;
    return template.replace(/\{\{(\w+)\}\}/g, (_match, name: string) => String(params?.[name] ?? `{{${name}}}`));
  };

  const update = (patch: Partial<Settings>) => setSettings((previous) => ({ ...previous, ...patch }));

  const value = useMemo(
    () => ({
      settings,
      t,
      update,
      setLanguage: (language: Language) => update({ language }),
      setTheme: (theme: Theme) => update({ theme }),
      voiceLang: settings.language === "ta" ? "ta-IN" : settings.language === "hi" ? "hi-IN" : "en-IN",
    }),
    [settings],
  );

  return <SettingsContext.Provider value={value}>{children}</SettingsContext.Provider>;
}

export function useSettings() {
  const context = useContext(SettingsContext);
  if (!context) throw new Error("useSettings must be used inside SettingsProvider");
  return context;
}
