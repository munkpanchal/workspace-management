import base from "@workspace/config/eslint";

export default [...base, { languageOptions: { parserOptions: { tsconfigRootDir: import.meta.dirname } } }];
