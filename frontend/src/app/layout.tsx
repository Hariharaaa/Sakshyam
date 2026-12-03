import type { Metadata } from "next";
import { DM_Sans, Fraunces, Geist_Mono, IBM_Plex_Mono, Instrument_Serif, Inter, Noto_Sans_Telugu } from "next/font/google";
import "./globals.css";

// Fraunces (soft, optical-size serif) for display, DM Sans for text, IBM Plex Mono for labels and figures.
const fraunces = Fraunces({ variable: "--font-fraunces", subsets: ["latin"], style: ["normal", "italic"], axes: ["SOFT", "opsz"] });
const dmSans = DM_Sans({ variable: "--font-dmsans", subsets: ["latin"] });
const plex = IBM_Plex_Mono({ variable: "--font-plex", subsets: ["latin"], weight: ["400", "500"] });
const telugu = Noto_Sans_Telugu({ variable: "--font-telugu", subsets: ["telugu"] });
// Landing page: monospace headlines, an italic serif accent line and Inter body text.
const geistMono = Geist_Mono({ variable: "--font-geistmono", subsets: ["latin"] });
const instrument = Instrument_Serif({ variable: "--font-instrument", subsets: ["latin"], weight: "400", style: ["normal", "italic"] });
const inter = Inter({ variable: "--font-inter", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Sakshyam · Hyderabad",
  description: "Evidence-checked early warning for emerging urban crime trends",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${fraunces.variable} ${dmSans.variable} ${plex.variable} ${telugu.variable} ${geistMono.variable} ${instrument.variable} ${inter.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
