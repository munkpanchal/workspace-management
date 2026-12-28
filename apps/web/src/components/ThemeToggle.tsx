import { Button } from "@workspace/ui/components/button";
import { MoonIcon, SunIcon } from "@workspace/ui/components/icons";

import { useTheme } from "@/lib/theme";

export function ThemeToggle() {
  const { theme, toggle } = useTheme();
  return (
    <Button variant="ghost" size="icon-sm" onClick={toggle} aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}>
      {theme === "dark" ? <SunIcon /> : <MoonIcon />}
    </Button>
  );
}
