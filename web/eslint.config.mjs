// ESLint flat config (ESLint 9 / Next 16). The original FE1.3 sketch named an
// `.eslintrc.json`, but eslint-config-next@16 requires ESLint >=9, whose default is
// the flat-config format. eslint-config-next@16 ships native flat-config entrypoints
// (`/core-web-vitals`, `/typescript` — both flat arrays), so they spread in directly
// (no FlatCompat bridge, which trips an ESLint-9 circular-validation bug).
import nextCoreWebVitals from "eslint-config-next/core-web-vitals";
import nextTypescript from "eslint-config-next/typescript";

const eslintConfig = [
  { ignores: [".next/**", "node_modules/**"] },
  ...nextCoreWebVitals,
  ...nextTypescript,
];

export default eslintConfig;
