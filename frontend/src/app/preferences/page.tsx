import type { Metadata } from "next";

import { PreferencesEditor } from "@/components/PreferencesEditor";

export const metadata: Metadata = { title: "Preferences · Sports Radar" };

export default function PreferencesPage() {
  return <PreferencesEditor />;
}
