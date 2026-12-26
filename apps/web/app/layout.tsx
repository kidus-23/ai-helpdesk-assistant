import type { Metadata, Viewport } from "next";
import "./globals.css";
import { AppHeader } from "@/components/AppHeader";
import { IdentityContent, IdentityProvider } from "@/components/IdentityProvider";

export const metadata: Metadata = {
  title: "Helpdesk Assistant",
  description: "Permission-aware investigation console for assigned IT support work",
};

export const viewport: Viewport = {
  themeColor: "#101820",
  colorScheme: "dark",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <a className="hd-skip-link" href="#main-content">
          Skip to main content
        </a>
        <IdentityProvider>
          <div className="hd-shell">
            <AppHeader />
            <IdentityContent>{children}</IdentityContent>
          </div>
        </IdentityProvider>
      </body>
    </html>
  );
}
