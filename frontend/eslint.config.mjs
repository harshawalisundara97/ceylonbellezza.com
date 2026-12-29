import { defineConfig, globalIgnores } from "eslint/config";
import nextCoreWebVitals from "eslint-config-next/core-web-vitals";

export default defineConfig([
  ...nextCoreWebVitals,
  globalIgnores([".next/**", "out/**", "build/**", "next-env.d.ts", "test-results/**"]),
  {
    rules: {
      // New advice in eslint-plugin-react-hooks 7. The effects it flags load data or reset
      // state when a prop changes, and work as intended. Kept visible as warnings.
      "react-hooks/set-state-in-effect": "warn",
    },
  },
]);
