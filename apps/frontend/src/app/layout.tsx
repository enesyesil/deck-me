import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";
import Providers from "@/components/Providers";
import Sidebar from "@/components/Sidebar";
import TopBar from "@/components/TopBar";
import StatusBar from "@/components/StatusBar";

const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
});

const jetbrains = JetBrains_Mono({
  variable: "--font-jetbrains",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Deck-Me",
  description: "AI-powered presentation generator — local, private, beautiful.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${inter.variable} ${jetbrains.variable}`}>
        <Providers>
          <div className="app-shell">
            <Sidebar />
            <div className="main-area">
              <TopBar />
              <div className="content-area">
                <div className="content-inner animate-in">
                  {children}
                </div>
              </div>
              <StatusBar />
            </div>
          </div>
        </Providers>
      </body>
    </html>
  );
}
