import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { Languages } from "lucide-react";

type Preference = "auto" | "en" | "zh";
export type Translate = (en: string, zh: string) => string;
const storageKey = "lumina.language";
function preference(): Preference {
  try {
    const p = localStorage.getItem(storageKey);
    return p === "en" || p === "zh" ? p : "auto";
  } catch {
    return "auto";
  }
}
function browserLanguage() {
  for (const tag of navigator.languages?.length
    ? navigator.languages
    : [navigator.language]) {
    const lang = tag.toLowerCase().split(/[-_]/)[0];
    if (lang === "zh" || lang === "en") return lang;
  }
  return "en";
}
const context = createContext<{
  choice: Preference;
  choose: (value: Preference) => void;
  tr: Translate;
  zh: boolean;
} | null>(null);

export function useLocale() {
  const value = useContext(context);
  if (!value) throw new Error("Missing language provider");
  return value;
}

export function LocaleProvider({ children }: { children: ReactNode }) {
  const [choice, set] = useState(preference);
  const [system, detect] = useState(browserLanguage);
  const zh = (choice === "auto" ? system : choice) === "zh";
  const tr: Translate = (en, cn) => (zh ? cn : en);
  function choose(value: Preference) {
    set(value);
    try {
      localStorage.setItem(storageKey, value);
    } catch {
      /* Session only */
    }
  }
  useEffect(() => {
    const refresh = () => detect(browserLanguage());
    const sync = (e: StorageEvent) => {
      if (e.key === storageKey || e.key === null) set(preference());
    };
    window.addEventListener("languagechange", refresh);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener("languagechange", refresh);
      window.removeEventListener("storage", sync);
    };
  }, []);
  useEffect(() => {
    document.documentElement.lang = zh ? "zh-CN" : "en";
    document.title = tr("Lumina · API Gateway", "Lumina · API 网关");
  }, [zh]);
  return (
    <context.Provider value={{ choice, choose, zh, tr }}>
      {children}
    </context.Provider>
  );
}

export function LanguagePicker() {
  const { choice, choose, tr } = useLocale();
  return (
    <div className="language-picker">
      <Languages size={17} aria-hidden />
      <select
        aria-label={tr("Language", "语言")}
        value={choice}
        onChange={(e) => choose(e.target.value as Preference)}
      >
        <option value="auto">{tr("Auto", "自动")}</option>
        <option value="zh" lang="zh-CN">
          简体中文
        </option>
        <option value="en" lang="en">
          English
        </option>
      </select>
    </div>
  );
}
