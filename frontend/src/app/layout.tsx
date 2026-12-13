import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "KAAVAL AI — AI-Assisted Cyber Investigation & Digital Evidence Analysis",
  description:
    "Restricted access portal for authorised cyber investigation personnel (Prototype / Demonstration Environment).",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#F5F8FC] text-[#071426] antialiased">
        {children}
      </body>
    </html>
  );
}
