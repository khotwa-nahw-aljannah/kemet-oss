// بيصوّر الـrender الحقيقي للتطبيق من كروم headless عن طريق CDP.
// مفيش مكتبات: Node 22 فيه WebSocket جاهز.
//
//   node web/preview/shoot.mjs <baseUrl> <outDir> [plan]
//
// الخطة: مجموعة لقطات، كل واحدة بتحدد المقاس والإجراءات اللي تتشغّل قبل التصوير.

import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";

const baseUrl = process.argv[2] || "http://127.0.0.1:8765";
const outDir = process.argv[3] || "/downloads/shots";
const planName = process.argv[4] || "full";
const PORT = 9333;
mkdirSync(outDir, { recursive: true });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// محادثات محلية واقعية: عشان السايدبار يبان زي ما أحمد هيشوفه.
const SEED = `(() => {
  const now = Date.now();
  const at = (h) => new Date(now - h * 3600000).toISOString();
  const store = {
    today: new Date().toISOString(),
    current: null,
    items: [
      { id: "conv-shared", title: "المحادثة المشتركة", created: at(72), last_at: at(1),
        shared: true, channels: ["telegram", "whatsapp", "app"],
        messages: [{ who: "user", text: "السؤال من تليجرام، والرد رجع على واتساب", at: at(1) }] },
      { id: "c-nahw", title: "إعراب الفاعل في سورة البقرة", created: at(6), last_at: at(0.3),
        channels: ["app"], messages: [{ who: "user", text: "الفاعل مرفوع وعلامة رفعه الضمة الظاهرة", at: at(0.3) }] },
      { id: "c-plan", title: "خطة مراجعة النحو قبل الامتحان", created: at(9), last_at: at(2),
        channels: ["app"], messages: [{ who: "user", text: "قسمتها على ٤ أيام، وأثقل يوم السبت", at: at(2) }] },
      { id: "c-ki", title: "كيمياء: التفاعلات العضوية", created: at(26), last_at: at(22),
        channels: ["app"], messages: [{ who: "user", text: "الألكانات بتتفاعل بالاستبدال مش بالإضافة", at: at(22) }] },
      { id: "c-fiqh", title: "مراجعة الفقه: باب الطهارة", created: at(52), last_at: at(30),
        channels: ["app"], messages: [{ who: "user", text: "الأسئلة اللي غلطت فيها اتجمعت في دفتر الأخطاء", at: at(30) }] },
      { id: "c-azhar", title: "خطة الثانوية الأزهرية", created: at(200), last_at: at(160),
        channels: ["app"], messages: [{ who: "user", text: "اتفقنا على ٣ ساعات مذاكرة يوميًا", at: at(160) }] }
    ]
  };
  localStorage.setItem("kemet.conversations.v1", JSON.stringify(store));
  localStorage.removeItem("kemet.lang");
  localStorage.removeItem("kemet.theme");
})()`;

async function httpJson(path) {
  const response = await fetch(`http://127.0.0.1:${PORT}${path}`);
  return response.json();
}

class Cdp {
  constructor(url) {
    this.ws = new WebSocket(url);
    this.id = 0;
    this.pending = new Map();
    this.ready = new Promise((resolve) => {
      this.ws.addEventListener("open", () => resolve());
    });
    this.ws.addEventListener("message", (event) => {
      const message = JSON.parse(event.data);
      if (message.id && this.pending.has(message.id)) {
        const { resolve, reject } = this.pending.get(message.id);
        this.pending.delete(message.id);
        if (message.error) reject(new Error(JSON.stringify(message.error)));
        else resolve(message.result);
      }
    });
  }

  send(method, params = {}, sessionId) {
    const id = ++this.id;
    const payload = { id, method, params };
    if (sessionId) payload.sessionId = sessionId;
    this.ws.send(JSON.stringify(payload));
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      setTimeout(() => {
        if (this.pending.has(id)) {
          this.pending.delete(id);
          reject(new Error("timeout " + method));
        }
      }, 45000);
    });
  }
}

const PLANS = {
  full: [
    { name: "01-desktop-welcome", width: 1440, height: 900, url: "/?intro=0" },
    {
      name: "02-desktop-chat", width: 1440, height: 900, url: "/?intro=0",
      after: "document.getElementById('newChatButton').click();", settle: 1600,
    },
    {
      name: "03-desktop-light", width: 1440, height: 900, url: "/?intro=0",
      after: "document.getElementById('themeToggle').click();", settle: 1600,
    },
    {
      name: "04-desktop-english", width: 1440, height: 900, url: "/?intro=0",
      after: "document.getElementById('langToggle').click();", settle: 1400,
    },
    {
      name: "05-desktop-today", width: 1440, height: 900, url: "/?intro=0",
      after: "document.getElementById('todayButton').click();", settle: 1800,
    },
    {
      name: "05b-desktop-themes", width: 1440, height: 900, url: "/?intro=0",
      after: "document.getElementById('todayButton').click(); setTimeout(() => document.getElementById('appearanceBlock').scrollIntoView({block: 'start'}), 900);",
      settle: 2400,
    },
    { name: "06-mobile-list", width: 390, height: 844, mobile: true, url: "/?intro=0" },
    {
      name: "07-mobile-chat", width: 390, height: 844, mobile: true, url: "/?intro=0",
      after: "document.getElementById('newChatButton').click();", settle: 1600,
    },
    {
      name: "08-mobile-drawer", width: 390, height: 844, mobile: true, url: "/?intro=0",
      after: "document.getElementById('menuButton').click();", settle: 700,
    },
    { name: "09-intro-frame", width: 390, height: 844, mobile: true, url: "/?intro=1", wait: 850 },
  ],
  before: [
    { name: "01-desktop-welcome", width: 1440, height: 900, url: "/?intro=0" },
    {
      name: "02-desktop-chat", width: 1440, height: 900, url: "/?intro=0",
      after: "document.getElementById('newChatButton').click();", settle: 1600,
    },
    { name: "06-mobile-list", width: 390, height: 844, mobile: true, url: "/?intro=0" },
    {
      name: "07-mobile-chat", width: 390, height: 844, mobile: true, url: "/?intro=0",
      after: "document.getElementById('newChatButton').click();", settle: 1600,
    },
    { name: "09-intro-frame", width: 390, height: 844, mobile: true, url: "/?intro=1", wait: 850 },
  ],
};

async function main() {
  const chrome = spawn("google-chrome", [
    "--headless=new",
    "--disable-gpu",
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--hide-scrollbars",
    "--force-color-profile=srgb",
    `--remote-debugging-port=${PORT}`,
    "--user-data-dir=/tmp/kemet-chrome-profile",
    "about:blank",
  ], { stdio: "ignore" });

  try {
    let version = null;
    for (let i = 0; i < 40 && !version; i++) {
      try {
        version = await httpJson("/json/version");
      } catch (error) {
        await sleep(250);
      }
    }
    if (!version) throw new Error("chrome didn't start");

    const cdp = new Cdp(version.webSocketDebuggerUrl);
    await cdp.ready;
    const { targetId } = await cdp.send("Target.createTarget", { url: "about:blank" });
    const { sessionId } = await cdp.send("Target.attachToTarget", { targetId, flatten: true });

    const call = (method, params) => cdp.send(method, params, sessionId);
    await call("Page.enable");
    await call("Runtime.enable");

    const evaluate = async (expression) => {
      const result = await call("Runtime.evaluate", {
        expression, awaitPromise: true, returnByValue: true,
      });
      if (result.exceptionDetails) {
        throw new Error("page error: " + JSON.stringify(result.exceptionDetails.text || result.exceptionDetails));
      }
      return result.result?.value;
    };

    for (const shot of PLANS[planName]) {
      await call("Emulation.setDeviceMetricsOverride", {
        width: shot.width,
        height: shot.height,
        deviceScaleFactor: shot.mobile ? 2 : 1,
        mobile: Boolean(shot.mobile),
      });
      // نضيف المحادثات المحلية الأول، وبعدها تحميل نضيف عشان التطبيق يقراها.
      await call("Page.navigate", { url: baseUrl + "/?intro=0" });
      await sleep(700);
      await evaluate(SEED);
      await call("Page.navigate", { url: baseUrl + shot.url });
      await sleep(shot.wait || 1100);
      if (shot.after) {
        await evaluate(shot.after);
        await sleep(shot.settle || 900);
      }
      const { data } = await call("Page.captureScreenshot", { format: "png" });
      const file = `${outDir}/${shot.name}.png`;
      writeFileSync(file, Buffer.from(data, "base64"));
      console.log("saved", file);
    }

    await cdp.send("Target.closeTarget", { targetId });
  } finally {
    chrome.kill("SIGKILL");
  }
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
