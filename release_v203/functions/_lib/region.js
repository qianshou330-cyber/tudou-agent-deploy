/** Map Cloudflare request.cf to a Durable Object locationHint. */
export const HINT_LABELS = {
  apac: "亚太",
  wnam: "北美西",
  enam: "北美东",
  weur: "西欧",
  eeur: "东欧",
  oc: "大洋洲",
  me: "中东",
  sam: "南美",
  afr: "非洲",
};

const ME = new Set(["AE","SA","IL","QA","KW","IR","IQ","JO","LB","OM","BH","YE","PS","SY"]);

// colo is where the request actually landed; more reliable than GeoIP when they disagree.
const COLO_HINTS = {
  HKG: "apac", SIN: "apac", NRT: "apac", KIX: "apac", ICN: "apac", TPE: "apac",
  KHH: "apac", MNL: "apac", BKK: "apac", CGK: "apac", SGN: "apac", HAN: "apac",
  BOM: "apac", DEL: "apac", MAA: "apac", HYD: "apac", CCJ: "apac", CMB: "apac",
  KUL: "apac", HND: "apac", FUK: "apac", NGO: "apac", PNH: "apac", RGN: "apac",
  LAX: "wnam", SJC: "wnam", SEA: "wnam", PDX: "wnam", SFO: "wnam", SAN: "wnam",
  PHX: "wnam", LAS: "wnam", DEN: "wnam", SLC: "wnam", SMF: "wnam", YVR: "wnam",
  OAK: "wnam", BUR: "wnam", SJU: "enam",
  IAD: "enam", EWR: "enam", ATL: "enam", ORD: "enam", DFW: "enam", MIA: "enam",
  BOS: "enam", PHL: "enam", CLT: "enam", DTW: "enam", MSP: "enam", IAH: "enam",
  MCO: "enam", YYZ: "enam", YUL: "enam", YOW: "enam", MCI: "enam", STL: "enam",
  CLE: "enam", CMH: "enam", IND: "enam", BNA: "enam", TPA: "enam", FLL: "enam",
  LHR: "weur", AMS: "weur", FRA: "weur", CDG: "weur", MAD: "weur", BCN: "weur",
  MXP: "weur", MUC: "weur", DUB: "weur", ARN: "weur", CPH: "weur", OSL: "weur",
  BRU: "weur", ZRH: "weur", VIE: "weur", LIS: "weur", MAN: "weur", TXL: "weur",
  BER: "weur", HAM: "weur", DUS: "weur", GVA: "weur", HEL: "weur", GOT: "weur",
  WAW: "eeur", PRG: "eeur", BUD: "eeur", OTP: "eeur", SOF: "eeur", KBP: "eeur",
  RIX: "eeur", VNO: "eeur", TLL: "eeur", KIV: "eeur", BEG: "eeur", ZAG: "eeur",
  SYD: "oc", MEL: "oc", BNE: "oc", AKL: "oc", ADL: "oc", PER: "oc", CBR: "oc",
  DXB: "me", BAH: "me", DOH: "me", RUH: "me", JED: "me", AMM: "me", TLV: "me",
  MCT: "me", AUH: "me", KWI: "me",
  GRU: "sam", GIG: "sam", SCL: "sam", LIM: "sam", BOG: "sam", EZE: "sam",
  MDE: "sam", UIO: "sam", CCS: "sam", ASU: "sam", MVD: "sam",
  JNB: "afr", CPT: "afr", LOS: "afr", ACC: "afr", NBO: "afr", CAI: "afr",
  ALG: "afr", CAS: "afr", TUN: "afr", DAR: "afr",
};

export function pickHint(cf) {
  if (!cf) return "apac";
  const country = String(cf.country || "").toUpperCase();
  const continent = String(cf.continent || "").toUpperCase();
  const lon = Number(cf.longitude);
  const colo = String(cf.colo || "").toUpperCase();

  // Mainland China and nearby always use Asia-Pacific, even if the request
  // happens to egress through a farther colo.
  if (country === "CN" || country === "HK" || country === "MO" || country === "TW") return "apac";

  if (COLO_HINTS[colo]) return COLO_HINTS[colo];

  if (ME.has(country)) return "me";
  if (continent === "OC") return "oc";
  if (continent === "AF") return "afr";
  if (continent === "SA") return "sam";
  if (continent === "AS") return "apac";
  if (continent === "EU") {
    if (Number.isFinite(lon) && lon >= 16) return "eeur";
    return "weur";
  }
  if (continent === "NA") {
    if (Number.isFinite(lon) && lon <= -100) return "wnam";
    return "enam";
  }
  return "apac";
}

export function normalizeHint(h) {
  const k = String(h || "").toLowerCase();
  return Object.prototype.hasOwnProperty.call(HINT_LABELS, k) ? k : "";
}
