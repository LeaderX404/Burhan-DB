import { readFileSync, writeFileSync } from "node:fs";
const event = JSON.parse(readFileSync(process.argv[2], "utf8"));
const r = event.release;
if (event.action !== "published" || !r || r.draft || !r.published_at ||
    event.repository?.full_name !== "LeaderX404/Burhan-DB")
  throw new Error("Expected a published Burhan-DB release.");
const url = new URL(r.html_url);
if (url.origin !== "https://github.com" ||
    !url.pathname.startsWith("/LeaderX404/Burhan-DB/releases/tag/"))
  throw new Error("Unexpected release URL.");
const tag = String(r.tag_name ?? "").replace(/[\r\n]/g, " ");
if (!tag) throw new Error("Missing release tag.");
const notes = typeof r.body === "string" ? r.body : "";
const draft = `# مسودة للمراجعة — Burhan-DB ${tag}

صدر تحديث من قاعدة البرهان. اقرأ ملاحظات الإصدار الأصلية وراجع الأدلة والحدود قبل المشاركة.
${url.href}

Burhan-DB ${tag} is available. Review the original release notes, evidence and limitations before sharing.
${url.href}

## Original release notes (unmodified)
${notes}
`;
writeFileSync(process.argv[3], draft, "utf8");
