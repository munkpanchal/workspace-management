import base from "@workspace/config/eslint";

export default [
  ...base,
  { languageOptions: { parserOptions: { tsconfigRootDir: import.meta.dirname } } },
  // shadcn-generated primitives are owned verbatim from the CLI; do not restyle them for lint.
  { files: ["src/components/**"], rules: { "@typescript-eslint/consistent-type-imports": "off" } },
];
