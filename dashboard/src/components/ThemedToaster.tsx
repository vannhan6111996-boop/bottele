import { Toaster } from "sonner";
import { useTheme } from "@/context/ThemeContext";

export function ThemedToaster() {
  const { resolvedTheme } = useTheme();
  return (
    <Toaster
      richColors
      position="top-right"
      theme={resolvedTheme}
      toastOptions={{ className: "font-sans" }}
    />
  );
}
