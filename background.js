const POLL_MINUTES = 5;

async function getOrgInfo() {
  const res = await fetch("https://claude.ai/api/organizations", {
    credentials: "include"
  });
  if (!res.ok) throw new Error(`orgs HTTP ${res.status}`);
  const orgs = await res.json();

  const cookie = await chrome.cookies.get({
    url: "https://claude.ai",
    name: "lastActiveOrg"
  });

  const active = orgs.find((o) => o.uuid === cookie?.value) || orgs[0];
  if (!active) return null;

  return {
    org_id: active.uuid,
    org_name: active.name || "",
    plan: active.rate_limit_tier || active.billing_type || ""
  };
}

async function fetchJsonOrNull(url) {
  try {
    const res = await fetch(url, { credentials: "include" });
    if (!res.ok) return { _http_status: res.status };
    return await res.json();
  } catch {
    return null;
  }
}

async function pollAndLog() {
  try {
    const org = await getOrgInfo();
    if (!org?.org_id) {
      console.warn("[claude-csv-logger] No orgId found");
      return;
    }

    const base = `https://claude.ai/api/organizations/${org.org_id}`;
    const [usage, overage, prepaid] = await Promise.all([
      fetchJsonOrNull(`${base}/usage`),
      fetchJsonOrNull(`${base}/overage_spend_limit`),
      fetchJsonOrNull(`${base}/prepaid/credits`)
    ]);

    const payload = {
      timestamp_utc: new Date().toISOString(),
      source: "background_poll_full",
      org,
      usage,
      overage,
      prepaid
    };

    await fetch("http://127.0.0.1:8765/usage", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
  } catch (err) {
    console.warn("[claude-csv-logger] Poll failed:", err.message);
  }
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create("pollClaudeUsage", { periodInMinutes: POLL_MINUTES });
  pollAndLog();
});

chrome.runtime.onStartup.addListener(() => {
  chrome.alarms.create("pollClaudeUsage", { periodInMinutes: POLL_MINUTES });
  pollAndLog();
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === "pollClaudeUsage") pollAndLog();
});