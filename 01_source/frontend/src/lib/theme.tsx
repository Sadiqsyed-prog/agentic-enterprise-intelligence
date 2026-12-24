import { createContext, ReactNode, useContext, useEffect, useState } from "react";

export type ThemeId = "cobalt" | "obsidian" | "sage" | "terracotta" | "silver";

export interface ThemeOption {
  id: ThemeId;
  name: string;
  tagline: string;
  recommended?: boolean;
  isDark: boolean;
  preview: {
    rail: string;
    canvas: string;
    surface: string;
    inset: string;
    shadow: string;
    highlight: string;
    accent: string;
    secondary: string;
    text: string;
  };
}

export const THEME_OPTIONS: ThemeOption[] = [
  {
    id: "cobalt",
    name: "Porcelain Cobalt",
    tagline: "Soft cool ceramic clay · Extruded surfaces & deep ultramarine",
    recommended: true,
    isDark: false,
    preview: {
      rail: "#E4ECF4",
      canvas: "#E9EFF6",
      surface: "#EDF2F8",
      inset: "#DEE6F0",
      shadow: "rgba(154, 170, 192, 0.55)",
      highlight: "rgba(255, 255, 255, 0.9)",
      accent: "#2452D6",
      secondary: "#D97706",
      text: "#141D2E",
    },
  },
  {
    id: "obsidian",
    name: "Titanium Dark",
    tagline: "Matte graphite hardware · Tactile charcoal & electric cyan",
    isDark: true,
    preview: {
      rail: "#1B2028",
      canvas: "#1E232D",
      surface: "#232934",
      inset: "#171B23",
      shadow: "rgba(8, 10, 15, 0.72)",
      highlight: "rgba(58, 68, 86, 0.45)",
      accent: "#38BDF8",
      secondary: "#34D399",
      text: "#EFF4FA",
    },
  },
  {
    id: "sage",
    name: "Mineral Sage",
    tagline: "Calm Nordic eucalyptus · Soft stone relief & botanical teal",
    isDark: false,
    preview: {
      rail: "#DFE7E5",
      canvas: "#E5ECEA",
      surface: "#E9F0EE",
      inset: "#D8E2DF",
      shadow: "rgba(150, 168, 162, 0.55)",
      highlight: "rgba(255, 255, 255, 0.88)",
      accent: "#0E6358",
      secondary: "#C26B27",
      text: "#13201D",
    },
  },
  {
    id: "terracotta",
    name: "Limestone Clay",
    tagline: "Warm anodized limestone · Sculpted earth & burnt sienna",
    isDark: false,
    preview: {
      rail: "#E5DFD7",
      canvas: "#ECE6DF",
      surface: "#EFEAE4",
      inset: "#DFD8CE",
      shadow: "rgba(174, 164, 152, 0.58)",
      highlight: "rgba(255, 253, 249, 0.88)",
      accent: "#B84724",
      secondary: "#0E6358",
      text: "#1F1A17",
    },
  },
  {
    id: "silver",
    name: "Platinum Indigo",
    tagline: "Brushed silver watch dial · Sculpted pewter & deep indigo",
    isDark: false,
    preview: {
      rail: "#E3E5EA",
      canvas: "#E9EAEE",
      surface: "#EDEFF3",
      inset: "#DCDEE6",
      shadow: "rgba(162, 166, 178, 0.56)",
      highlight: "rgba(255, 255, 255, 0.9)",
      accent: "#3730A3",
      secondary: "#0D9488",
      text: "#161820",
    },
  },
];

const THEME_STORAGE_KEY = "aei_ui_theme";
const VALID_THEMES = new Set<string>(THEME_OPTIONS.map((t) => t.id));

interface ThemeContextValue {
  theme: ThemeId;
  setTheme: (id: ThemeId) => void;
  activeOption: ThemeOption;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

function readInitialTheme(): ThemeId {
  if (typeof window === "undefined") return "cobalt";
  const saved = window.localStorage.getItem(THEME_STORAGE_KEY);
  if (saved && VALID_THEMES.has(saved)) {
    return saved as ThemeId;
  }
  return "cobalt";
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setThemeState] = useState<ThemeId>(readInitialTheme);

  useEffect(() => {
    if (typeof document !== "undefined") {
      document.documentElement.setAttribute("data-theme", theme);
    }
    if (typeof window !== "undefined") {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    }
  }, [theme]);

  const setTheme = (id: ThemeId) => {
    setThemeState(id);
  };

  const activeOption = THEME_OPTIONS.find((t) => t.id === theme) ?? THEME_OPTIONS[0];

  return (
    <ThemeContext.Provider value={{ theme, setTheme, activeOption }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme(): ThemeContextValue {
  const ctx = useContext(ThemeContext);
  if (!ctx) {
    throw new Error("useTheme must be used inside ThemeProvider");
  }
  return ctx;
}
