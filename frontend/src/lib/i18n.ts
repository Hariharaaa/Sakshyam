"use client";
// UI labels in English and Telugu. Event summaries stay in English (extraction is English-first).
// Telugu strings need a native speaker's check before any real use.
import { useSession, type Lang } from "./session";

const D = {
  appName: ["Sakshyam", "సాక్ష్యం"],
  tagline: ["Evidence-checked early warning for emerging urban crime trends", "ఆధారాలతో ధృవీకరించిన ముందస్తు నేర హెచ్చరికలు"],
  enter: ["Enter command centre", "కమాండ్ సెంటర్‌లోకి ప్రవేశించండి"],
  heroTitle: ["Evidence before alarm", "హెచ్చరికకు ముందే సాక్ష్యం"],
  heroSub: [
    "Crime surges don't wait for annual reports. Sakshyam reads the news as it breaks, checks every claim, and only raises an alert a person has approved.",
    "నేరాల పెరుగుదల వార్షిక నివేదికల కోసం ఆగదు. సాక్ష్యం వార్తలను వెంటనే చదివి, ప్రతి సమాచారాన్ని పరిశీలించి, అధికారి ఆమోదించిన హెచ్చరికను మాత్రమే పంపుతుంది.",
  ],
  signIn: ["Sign in", "సైన్ ఇన్"],
  signOut: ["Sign out", "సైన్ అవుట్"],
  dashboard: ["Dashboard", "డాష్‌బోర్డ్"],
  map: ["Live map", "ప్రత్యక్ష మ్యాప్"],
  alerts: ["Alerts & Passport", "హెచ్చరికలు & పాస్‌పోర్ట్"],
  zones: ["Followed zones", "అనుసరిస్తున్న ప్రాంతాలు"],
  trends: ["Trends & official", "ధోరణులు & అధికారిక గణాంకాలు"],
  replay: ["Replay", "రీప్లే"],
  protected: ["Official figures", "అధికారిక గణాంకాలు"],
  morning: ["Good morning", "శుభోదయం"],
  afternoon: ["Good afternoon", "శుభ మధ్యాహ్నం"],
  evening: ["Good evening", "శుభ సాయంత్రం"],
  simulated: ["Simulated data", "అనుకరణ డేటా"],
  narcotics: ["Narcotics", "మాదక ద్రవ్యాలు"],
  thisWeek: ["This week", "ఈ వారం"],
  verifiedEvents: ["Counted events this week", "ఈ వారం లెక్కించిన ఘటనలు"],
  awaiting: ["Awaiting review", "సమీక్ష కోసం వేచి ఉన్నవి"],
  held: ["Held by Passport", "పాస్‌పోర్ట్ నిలిపినవి"],
  lowData: ["Low-data areas", "తక్కువ సమాచార ప్రాంతాలు"],
  needsAttention: ["Needs your attention", "మీ దృష్టి అవసరం"],
  recent: ["Latest events", "తాజా ఘటనలు"],
  viewAll: ["View all", "అన్నీ చూడండి"],
  approve: ["Approve", "ఆమోదించు"],
  reject: ["Reject", "తిరస్కరించు"],
  hold: ["Hold", "నిలిపివేయి"],
  follow: ["Follow zone", "ప్రాంతాన్ని అనుసరించు"],
  following: ["Following", "అనుసరిస్తున్నారు"],
  noAccess: ["Your role does not have access to this screen.", "ఈ స్క్రీన్‌కు మీ హోదాకు అనుమతి లేదు."],
  Unverified: ["Unverified", "ధృవీకరించబడలేదు"],
  Reported: ["Reported", "నివేదించబడింది"],
  Corroborated: ["Corroborated", "బలపరచబడింది"],
  "Officially confirmed": ["Officially confirmed", "అధికారికంగా ధృవీకరించబడింది"],
  Debunked: ["Debunked", "తప్పని తేలింది"],
} as const;

export type TKey = keyof typeof D;

export function useT() {
  const lang: Lang = useSession()?.lang ?? "en";
  return (k: TKey) => D[k][lang === "te" ? 1 : 0];
}
