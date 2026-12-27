/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        coffee: {
          50: "#FBF7F1",
          100: "#F3EADD",
          200: "#E6D6C2",
          300: "#D3B79B",
          400: "#B98E68",
          500: "#9C6F4B",
          600: "#7A5238",
          700: "#68452F",
          800: "#4A3124",
          900: "#30231C",
          950: "#241A14",
        },
        ivory: {
          50: "#FDFBF7",
          100: "#F7F3EC",
          200: "#EDE6D9",
          300: "#DED3C2",
        },
        gold: {
          200: "#E8D3AE",
          300: "#D9B984",
          400: "#C49A55",
          500: "#B08445",
          600: "#8E6736",
        },
        amber: {
          200: "#F4DCB4",
          300: "#E8B96B",
          400: "#D9A85C",
          500: "#C49A55",
        },
        // Kept as aliases so the existing dark app shell remains coherent
        // while the palette is coffee/ivory/gold.
        night: {
          900: "#30231C",
          800: "#3B291F",
          700: "#4A3124",
          600: "#5A3D2C",
          500: "#6B4A35",
        },
        brand: {
          50: "#FBF7F1",
          100: "#F3EADD",
          200: "#E6D6C2",
          300: "#D9B984",
          400: "#C49A55",
          500: "#B08445",
          600: "#68452F",
          700: "#573826",
          800: "#442C1E",
          900: "#30231C",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
        display: ["Fraunces", "Georgia", "Cambria", "serif"],
      },
      boxShadow: {
        glow: "0 18px 50px rgba(104, 69, 47, 0.22)",
        soft: "0 20px 60px rgba(48, 35, 28, 0.18)",
        card: "0 12px 34px rgba(48, 35, 28, 0.08)",
        gold: "0 0 0 1px rgba(196, 154, 85, 0.35), 0 18px 44px rgba(104, 69, 47, 0.16)",
      },
      outlineColor: {
        gold: "#C49A55",
      },
      ringColor: {
        gold: "#C49A55",
      },
      animation: {
        "orb-pulse": "orbPulse 5s ease-in-out infinite",
        "orb-spin": "orbSpin 18s linear infinite",
        "orb-wave": "orbWave 2.4s ease-in-out infinite",
        float: "float 7s ease-in-out infinite",
        "fade-up": "fadeUp 0.6s ease-out both",
        "reveal": "reveal 0.7s cubic-bezier(0.22, 1, 0.36, 1) both",
        "pulse-soft": "pulseSoft 2.4s ease-in-out infinite",
        wave: "wave 1.2s ease-in-out infinite",
      },
      keyframes: {
        orbPulse: {
          "0%, 100%": { transform: "scale(1)", opacity: "0.75" },
          "50%": { transform: "scale(1.08)", opacity: "1" },
        },
        orbSpin: {
          to: { transform: "rotate(360deg)" },
        },
        orbWave: {
          "0%, 100%": { transform: "scaleX(0.92) scaleY(1)", opacity: "0.65" },
          "50%": { transform: "scaleX(1.06) scaleY(1.08)", opacity: "1" },
        },
        float: {
          "0%, 100%": { transform: "translateY(0)" },
          "50%": { transform: "translateY(-12px)" },
        },
        fadeUp: {
          from: { opacity: "0", transform: "translateY(16px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        reveal: {
          from: { opacity: "0", transform: "translateY(24px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        pulseSoft: {
          "0%, 100%": { opacity: "0.55", transform: "scale(1)" },
          "50%": { opacity: "1", transform: "scale(1.06)" },
        },
        wave: {
          "0%, 100%": { transform: "scaleY(0.45)" },
          "50%": { transform: "scaleY(1)" },
        },
      },
    },
  },
  plugins: [],
};
