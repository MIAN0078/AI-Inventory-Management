import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = { title: "Stockwise | Inventory", description: "Inventory operations, stock visibility, and product management" };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) { return <html lang="en"><body>{children}</body></html>; }
