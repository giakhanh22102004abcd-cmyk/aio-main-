// Kiểm tra giao diện trên trình duyệt thật (Chrome headless, điều khiển qua giao thức DevTools).
//
// Kiểm thử Python (streamlit AppTest) chạy cả ứng dụng nhưng không vẽ CSS và không
// chạy JavaScript, nên không thấy những thứ dựa vào cấu trúc bên trong của Streamlit:
// chữ tiếng Việt của ô tải tệp (ai_notebook/ui/i18n.js), cách hàng gợi ý xuống dòng,
// bề rộng thẻ kết quả, vùng bấm trên màn hình cảm ứng, việc tải lại trang không mất
// notebook. Script này mở ứng dụng đang chạy ở bề ngang máy tính và điện thoại rồi
// đo đúng những điều đó. Bản Streamlit mới đổi cấu trúc trang thì CI báo ngay.
//
// Dùng:   node scripts/ui_check.mjs [địa-chỉ] [--shots thư-mục]
//         Mặc định http://localhost:8501. Cần Node 22+ và Chrome hoặc Chromium
//         (đường dẫn khác thì đặt biến môi trường CHROME_PATH).
//         Thêm --docs docs/images để chụp lại các ảnh trong tài liệu thay vì kiểm tra
//         (tải mô hình tìm theo nghĩa trước để ảnh đúng như khi đã bật).
// Kết quả: mỗi điều kiểm tra một dòng ✓ / ✗; mã thoát 1 nếu có điều sai.
//          --shots lưu ảnh chụp từng bước vào thư mục đó (để xem lại khi CI đỏ).

import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const args = process.argv.slice(2);
const shotsAt = args.indexOf("--shots");
const SHOTS = shotsAt >= 0 ? args.splice(shotsAt, 2)[1] : null;
const docsAt = args.indexOf("--docs");
const DOCS = docsAt >= 0 ? args.splice(docsAt, 2)[1] : null;
const BASE = (args[0] || "http://localhost:8501").replace(/\/+$/, "");
const CHROME = process.env.CHROME_PATH || defaultChrome();

// Chữ tiếng Anh gốc của Streamlit không được lọt ra giao diện.
const ENGLISH = /Browse files|Drag and drop|Limit \d|per file|Press Enter|not allowed|Showing page|Unexpected error/;
const QUERY = "mảng đã sắp xếp";

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function defaultChrome() {
  if (process.platform === "win32") return "C:/Program Files/Google/Chrome/Application/chrome.exe";
  if (process.platform === "darwin") return "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
  return "google-chrome";
}

// ------------------------------------------------------------------ kết quả --

let failures = 0;
function check(name, ok, detail) {
  if (!ok) failures += 1;
  const extra = !ok && detail !== undefined ? ` — thực tế: ${JSON.stringify(detail)}` : "";
  console.log(`${ok ? "✓" : "✗"} ${name}${extra}`);
}

// ----------------------------------------------------------- Chrome + CDP --

const profile = mkdtempSync(join(tmpdir(), "nb-ui-check-"));
const flags = [
  "--headless=new",
  "--remote-debugging-port=0",
  `--user-data-dir=${profile}`,
  "--no-first-run",
  "--no-default-browser-check",
  "--hide-scrollbars",
  "--window-size=1280,800",
];
if (process.env.CI) flags.push("--no-sandbox"); // máy CI Ubuntu chặn sandbox của Chrome
const chrome = spawn(CHROME, [...flags, "about:blank"], { stdio: "ignore" });
chrome.once("error", (error) => {
  console.error(`Không chạy được Chrome (${CHROME}): ${error.message}. Đặt CHROME_PATH.`);
  process.exit(2);
});

async function debuggerUrl() {
  const portFile = join(profile, "DevToolsActivePort");
  for (let attempt = 0; attempt < 150; attempt += 1) {
    const port = existsSync(portFile) ? Number(readFileSync(portFile, "utf8").split("\n")[0]) : 0;
    if (port) {
      const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
      const page = targets.find((target) => target.type === "page");
      if (page) return page.webSocketDebuggerUrl;
    }
    await sleep(100);
  }
  throw new Error("Chrome không mở cổng gỡ lỗi");
}

const socket = new WebSocket(await debuggerUrl());
await new Promise((resolve) => socket.addEventListener("open", resolve, { once: true }));
let nextId = 1;
const pending = new Map();
socket.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  const waiter = message.id && pending.get(message.id);
  if (!waiter) return;
  pending.delete(message.id);
  if (message.error) waiter.reject(new Error(JSON.stringify(message.error)));
  else waiter.resolve(message.result);
});
const send = (method, params = {}) =>
  new Promise((resolve, reject) => {
    const id = nextId++;
    pending.set(id, { resolve, reject });
    socket.send(JSON.stringify({ id, method, params }));
  });

// Chạy một biểu thức trong trang. Các hàm tiện ích (textWidth, box, …) có sẵn ở window.__nb.
async function page(expression) {
  const reply = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
  if (reply.exceptionDetails) {
    throw new Error(reply.exceptionDetails.exception?.description || reply.exceptionDetails.text);
  }
  return reply.result.value;
}

async function waitFor(expression, label, timeout = 30000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    if (await page(expression)) return;
    await sleep(200);
  }
  throw new Error(`hết giờ chờ: ${label}`);
}

// Streamlit vẽ xong khi không còn phần tử "stale" và biểu tượng đang chạy đã tắt.
async function settle(extra = 800) {
  await sleep(300);
  await waitFor(
    `(() => {
      const status = document.querySelector('[data-testid="stStatusWidget"]');
      return !(status && /Running|Stop/i.test(status.innerText)) && !document.querySelector('[data-stale="true"]');
    })()`,
    "Streamlit vẽ xong",
  );
  await sleep(extra);
}

const HELPERS = `window.__nb = {
  box: (el) => el.getBoundingClientRect(),
  textWidth(el) {
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let left = Infinity, right = -Infinity;
    while (walker.nextNode()) {
      const range = document.createRange();
      range.selectNodeContents(walker.currentNode);
      const rect = range.getBoundingClientRect();
      if (rect.width) { left = Math.min(left, rect.left); right = Math.max(right, rect.right); }
    }
    return right > left ? right - left : 0;
  },
  button(text, scope = document) {
    return [...scope.querySelectorAll('button')].find((b) => b.innerText.trim() === text && b.offsetParent);
  },
  chips() {
    const holder = document.querySelector('.nb-marker-chips')
      ?.closest('[data-testid="element-container"], [data-testid="stElementContainer"]');
    const row = holder?.nextElementSibling;
    const buttons = row ? [...row.querySelectorAll('button')].filter((b) => b.offsetParent) : [];
    return { row, buttons };
  },
  overflow: () => document.documentElement.scrollWidth - window.innerWidth,
  english: () => (document.body.innerText.match(${ENGLISH}) || [null])[0],
};`;

async function open(url) {
  await send("Page.navigate", { url });
  await waitFor(`document.readyState === "complete" && !!document.querySelector('[data-testid="stApp"], .stApp')`, "tải trang");
  await settle(1500);
  await page(HELPERS);
}

async function click(text, scope = "document") {
  const found = await page(`(() => { const b = __nb.button(${JSON.stringify(text)}, ${scope}); if (b) b.click(); return !!b; })()`);
  if (!found) throw new Error(`không thấy nút "${text}"`);
}

async function shot(name) {
  if (!SHOTS) return;
  mkdirSync(SHOTS, { recursive: true });
  const { data } = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(join(SHOTS, `${name}.png`), Buffer.from(data, "base64"));
}

const SIDEBAR = `document.querySelector('[data-testid="stSidebar"]')`;

// ------------------------------------------------------------- các bước --

async function welcomeScreen(prefix) {
  const welcome = await page(`(() => {
    const zone = document.querySelector('[data-testid="stFileUploaderDropzone"]');
    const loader = [...document.querySelectorAll('iframe')]
      .find((frame) => (frame.getAttribute('srcdoc') || '').includes('nb-i18n-loader'));
    const holder = loader?.closest('[data-testid="element-container"], [data-testid="stElementContainer"]');
    const browse = zone?.querySelector('button');
    return {
      instructions: document.querySelector('[data-testid="stFileUploaderDropzoneInstructions"]')?.innerText || '',
      // Streamlit mới đặt biểu tượng (tên biểu tượng là chữ) cạnh chữ của nút: chỉ lấy phần chữ.
      browse: (browse?.querySelector('[data-testid="stMarkdownContainer"]') || browse)?.innerText.trim(),
      browseHeight: browse ? Math.round(__nb.box(browse).height) : 0,
      loaderHeight: holder ? __nb.box(holder).height : -1,
      facts: [...document.querySelectorAll('.nb-facts dt')].map((dt) => dt.innerText.trim()),
      samples: [...document.querySelectorAll('button')].map((b) => b.innerText.trim())
        .filter((text) => text === "Sổ tay nhân viên (công ty hư cấu)" || text === "Bài giảng tìm kiếm nhị phân"),
      english: __nb.english(),
      overflow: __nb.overflow(),
    };
  })()`);
  check(`${prefix}ô tải tệp ghi tiếng Việt ngay trong trang`, /Kéo thả tệp PDF vào đây/.test(welcome.instructions) && /[Tt]ối đa \d+ MB mỗi tệp/.test(welcome.instructions), welcome.instructions);
  check(`${prefix}nút của ô tải tệp tên "Chọn tệp"`, welcome.browse === "Chọn tệp", welcome.browse);
  check(`${prefix}không còn chữ tiếng Anh của Streamlit`, welcome.english === null, welcome.english);
  check(`${prefix}iframe nạp i18n.js không chiếm chỗ`, welcome.loaderHeight === 0, welcome.loaderHeight);
  check(`${prefix}không tràn ngang`, welcome.overflow <= 0, welcome.overflow);
  check(`${prefix}nói rõ bài toán, đầu vào, đầu ra, dùng vào việc gì, chưa làm được gì`, welcome.facts.join("|") === "Bài toán|Đầu vào|Đầu ra|Dùng vào|Chưa làm được", welcome.facts);
  check(`${prefix}có hai tài liệu mẫu, sổ tay doanh nghiệp đứng trước`, welcome.samples[0] === "Sổ tay nhân viên (công ty hư cấu)" && welcome.samples.length === 2, welcome.samples);
  return welcome;
}

async function chipsRow(prefix, { oneLine }) {
  const chips = await page(`(() => {
    const { row, buttons } = __nb.chips();
    if (!row) return null;
    const rowBox = __nb.box(row);
    return {
      labels: buttons.map((b) => b.innerText.trim()),
      tops: buttons.map((b) => Math.round(__nb.box(b).top)),
      slack: buttons.map((b) => Math.round(__nb.box(b).width - __nb.textWidth(b))),
      inside: buttons.every((b) => { const r = __nb.box(b); return r.left >= rowBox.left - 1 && r.right <= rowBox.right + 1; }),
      widest: Math.max(...buttons.map((b) => __nb.box(b).width)) / rowBox.width,
      // Khoảng cách giữa hai thẻ liền nhau trên cùng một dòng.
      gaps: buttons.slice(1).map((b, i) => [__nb.box(buttons[i]), __nb.box(b)])
        .filter(([a, b]) => Math.abs(a.top - b.top) < 2).map(([a, b]) => Math.round(b.left - a.right)),
    };
  })()`);
  if (!chips) return check(`${prefix}có hàng nút gợi ý`, false, null);
  check(`${prefix}hàng gợi ý có đủ 3 thẻ`, chips.labels.length === 3, chips.labels);
  check(`${prefix}mỗi thẻ rộng vừa chữ (đệm ≤ 48px)`, chips.slack.every((slack) => slack <= 48), chips.slack);
  check(`${prefix}thẻ nằm gọn trong hàng`, chips.inside);
  check(`${prefix}các thẻ đứng sát nhau (cách ≤ 16px)`, chips.gaps.every((gap) => gap >= 0 && gap <= 16), chips.gaps);
  if (oneLine) check(`${prefix}3 thẻ ngắn nằm trên một dòng`, new Set(chips.tops).size === 1, chips.tops);
  else check(`${prefix}thẻ không bị kéo giãn hết bề ngang`, chips.widest < 0.8, chips.widest);
}

// Những thứ dựa vào cấu trúc bên trong của Streamlit, không đo bằng chữ được: bản mới đổi tên
// phần tử thì CSS lặng lẽ mất tác dụng (đã xảy ra với ô nhập, hàng thẻ và danh sách tài liệu).
async function styling() {
  const look = await page(`(() => {
    const input = document.querySelector('[data-testid="stForm"] input[type="text"]');
    const field = input.closest('[data-baseweb="input"], [data-testid="stTextInputRootElement"]');
    const chosen = ${SIDEBAR}.querySelector('.stRadio input:checked')?.closest('label');
    const drop = ${SIDEBAR}.querySelector('[data-testid="stFileUploaderDropzoneInstructions"]');
    const button = [...document.querySelectorAll('[data-testid="stForm"] button')].find((el) => el.innerText.trim() === 'Tìm');
    return {
      row: [field, button].map((el) => el && __nb.box(el)).map((box) => box && [Math.round(box.top), Math.round(box.height)]),
      fills: chosen ? Math.round(__nb.box(chosen).width) - Math.round(__nb.box(${SIDEBAR}.querySelector('[data-testid="stFileUploaderDropzone"]')).width) : null,
      cut: [...drop.querySelectorAll('span, small, div')].filter((el) => el.scrollWidth > el.clientWidth + 1 && getComputedStyle(el).overflow !== 'visible').map((el) => el.innerText),
      glass: getComputedStyle(input).backgroundImage.includes('svg'),
      field: field ? getComputedStyle(field).backgroundColor : null,
      chosen: chosen ? getComputedStyle(chosen).backgroundColor : null,
      overlaps: [...document.querySelectorAll('.nb-tips li')].filter((li) => {
        const [key, result] = [...li.children].map((el) => __nb.box(el));
        return key.right > result.left && Math.abs(key.top - result.top) < key.height;
      }).map((li) => li.innerText),
    };
  })()`);
  check("ô hỏi có biểu tượng kính lúp, nền trắng", look.glass && look.field === "rgb(255, 255, 255)", look);
  const [[fieldTop, fieldHeight], [buttonTop, buttonHeight]] = look.row;
  check("ô hỏi và nút Tìm cao bằng nhau, thẳng hàng", Math.abs(fieldTop - buttonTop) <= 1 && Math.abs(fieldHeight - buttonHeight) <= 1, look.row);
  check("tài liệu đang đọc được tô nền", look.chosen !== null && look.chosen !== "rgba(0, 0, 0, 0)", look.chosen);
  check("dòng tài liệu dài hết bề ngang thanh bên", Math.abs(look.fills) <= 2, look.fills);
  check("chữ trong ô tải tệp ở thanh bên hiện đủ", look.cut.length === 0, look.cut);
  check("bảng “Các cách hỏi” không đè chữ lên nhau", look.overlaps.length === 0, look.overlaps);
}

async function desktop() {
  console.log("— Máy tính (1280×800)");
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false });
  await open(`${BASE}/`);
  await welcomeScreen("");
  await shot("may-tinh-1-man-hinh-chao");

  // Tệp sai loại: Streamlit báo lỗi bằng tiếng Anh — phải hiện tiếng Việt.
  await page(`(() => {
    const input = document.querySelector('[data-testid="stFileUploaderDropzoneInput"]');
    const files = new DataTransfer();
    files.items.add(new File(["xin chao"], "ghi-chu.txt", { type: "text/plain" }));
    input.files = files.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  })()`);
  // Hai kiểu: Streamlit 1.35 (stFileUploaderFile…) và bản mới (thẻ tệp stFileChip).
  const FILE = '[data-testid="stFileUploaderFile"], [data-testid="stFileChip"]';
  const ERROR = '[data-testid="stFileUploaderFileErrorMessage"], [data-testid="stFileChip"] [role="alert"]';
  const REMOVE = '[data-testid="stFileUploaderDeleteBtn"] button, [data-testid="stFileChipDeleteBtn"] button';
  await waitFor(`!!document.querySelector('${ERROR}')`, "lỗi tệp sai loại");
  await sleep(300);
  const rejected = await page(`(() => {
    const file = document.querySelector('${FILE}');
    return {
      error: file.querySelector('${ERROR}').textContent.trim(),
      remove: file.querySelector('${REMOVE}')?.getAttribute('aria-label'),
      english: __nb.english(),
    };
  })()`);
  check('tệp sai loại: lỗi "Chỉ nhận tệp PDF."', rejected.error === "Chỉ nhận tệp PDF.", rejected.error);
  check("nút bỏ tệp có tên đọc được", rejected.remove === "Bỏ tệp ghi-chu.txt", rejected.remove);
  check("lỗi không lộ chữ tiếng Anh", rejected.english === null, rejected.english);
  await page(`document.querySelector('${REMOVE}').click()`);
  await waitFor(`!document.querySelector('${FILE}')`, "bỏ tệp sai loại");

  // Mở bài giảng mẫu (có khung mã: kiểm tra được ảnh cắt từ PDF).
  await click("Bài giảng tìm kiếm nhị phân");
  await waitFor(`!!document.querySelector('.nb-doc-header')`, "mở tài liệu mẫu");
  await settle();
  const session = await page(`new URLSearchParams(location.search).get('phien')`);
  check("đường dẫn giữ mã phiên (?phien=…)", /^[0-9a-f]{32}$/.test(session || ""), session);
  await chipsRow("", { oneLine: true });
  await styling();
  await shot("may-tinh-2-mo-tai-lieu");

  // Đọc một mục từ dàn ý.
  await click("4. Giả mã", SIDEBAR);
  await waitFor(`[...document.querySelectorAll('[aria-level="2"]')].some((el) => el.innerText.includes('4. Giả mã'))`, "mục 4");
  await settle();
  const section = await page(`({
    marked: [...${SIDEBAR}.querySelectorAll('button[kind="primary"]')].map((b) => b.innerText.trim()).filter(Boolean),
    images: document.querySelectorAll('[data-testid="stImage"] img').length,
    cite: document.querySelector('.nb-cite')?.innerText.trim(),
    overflow: __nb.overflow(),
  })`);
  check("dàn ý đánh dấu mục đang đọc", section.marked.includes("4. Giả mã"), section.marked);
  check("mục 4 có ảnh cắt từ PDF", section.images >= 1, section.images);
  check("câu trả lời ghi nguồn: tệp, trang, mục", section.cite === "Nguồn “binary-search-algorithm.pdf”, trang 1, mục “4. Giả mã”", section.cite);
  check("trang đọc không tràn ngang", section.overflow <= 0, section.overflow);
  await shot("may-tinh-3-doc-muc");

  // Tìm theo nội dung: lời nhắc khi gõ, rồi thẻ kết quả rộng bằng hàng tìm kiếm.
  await page(`(() => { const input = document.querySelector('[data-testid="stForm"] input[type="text"]'); input.focus(); input.select(); return true; })()`);
  await send("Input.insertText", { text: QUERY });
  const hint = `document.querySelector('[data-testid="InputInstructions"]')?.innerText || ''`;
  await waitFor(`/Nhấn Enter để tìm/.test(${hint})`, "lời nhắc khi gõ", 5000).catch(() => {});
  const hintText = await page(hint);
  check('lời nhắc khi gõ là "Nhấn Enter để tìm"', hintText === "Nhấn Enter để tìm", hintText);
  await click("Tìm");
  await waitFor(`!!document.querySelector('.nb-hit')`, "kết quả tìm");
  await settle();
  const widths = await page(`(() => {
    const form = Math.round(__nb.box(document.querySelector('[data-testid="stForm"]')).width);
    return {
      form,
      hits: [...document.querySelectorAll('.nb-hit')].map((el) => Math.round(__nb.box(el).width)),
      note: Math.round(__nb.box(document.querySelector('.nb-note')).width),
    };
  })()`);
  check("thẻ kết quả rộng bằng hàng tìm kiếm", widths.hits.length > 0 && widths.hits.every((w) => Math.abs(w - widths.form) <= 2), widths);
  check("ghi chú rộng bằng hàng tìm kiếm", Math.abs(widths.note - widths.form) <= 2, widths);
  await shot("may-tinh-4-tim-noi-dung");

  // Tải lại trang (F5): notebook, câu đang xem và lịch sử phải còn nguyên.
  await send("Page.reload");
  await waitFor(`!!document.querySelector('.nb-hit')`, "kết quả tìm sau khi tải lại");
  await settle();
  await page(HELPERS);
  const reloaded = await page(`({
    session: new URLSearchParams(location.search).get('phien'),
    query: document.querySelector('[data-testid="stForm"] input[type="text"]')?.value,
    history: !!__nb.button(${JSON.stringify(QUERY)}, ${SIDEBAR}),
    outline: !!__nb.button("4. Giả mã", ${SIDEBAR}),
  })`);
  check("tải lại trang: cùng mã phiên", reloaded.session === session, reloaded.session);
  check("tải lại trang: câu đang xem còn nguyên", reloaded.query === QUERY, reloaded.query);
  check("tải lại trang: tài liệu và lịch sử còn nguyên", reloaded.history && reloaded.outline, reloaded);
}

async function phone() {
  console.log("— Điện thoại (375×812, màn hình cảm ứng)");
  await send("Emulation.setDeviceMetricsOverride", { width: 375, height: 812, deviceScaleFactor: 2, mobile: true });
  await send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 });
  await open(`${BASE}/`); // không có ?phien: một notebook mới
  const coarse = await page(`matchMedia('(pointer: coarse)').matches`);
  check("trình duyệt giả lập màn hình cảm ứng", coarse);
  const welcome = await welcomeScreen("điện thoại: ");
  check("điện thoại: nút chọn tệp cao ≥ 44px", welcome.browseHeight >= 44, welcome.browseHeight);
  await shot("dien-thoai-1-man-hinh-chao");

  await click("Sổ tay nhân viên (công ty hư cấu)"); // tình huống doanh nghiệp
  await waitFor(`!!document.querySelector('.nb-doc-header')`, "mở sổ tay mẫu");
  await settle();
  await chipsRow("điện thoại: ", { oneLine: false });
  const targets = await page(`(() => {
    const { buttons } = __nb.chips();
    const outline = [...${SIDEBAR}.querySelectorAll('.stButton button')].filter((b) => b.innerText.trim());
    return {
      chips: buttons.map((b) => Math.round(__nb.box(b).height)),
      outline: [...new Set(outline.map((b) => parseFloat(getComputedStyle(b).minHeight)))],
      overflow: __nb.overflow(),
    };
  })()`);
  check("điện thoại: thẻ gợi ý cao ≥ 44px", targets.chips.length > 0 && targets.chips.every((h) => h >= 44), targets.chips);
  check("điện thoại: dòng dàn ý cao ≥ 44px", targets.outline.length > 0 && targets.outline.every((h) => h >= 44), targets.outline);
  check("điện thoại: không tràn ngang", targets.overflow <= 0, targets.overflow);
  await shot("dien-thoai-2-mo-tai-lieu");

  // Nhân viên hỏi một quy định: nhận đúng mục, kèm nguồn để kiểm chứng.
  await page(`(() => { const input = document.querySelector('[data-testid="stForm"] input[type="text"]'); input.focus(); return true; })()`);
  await send("Input.insertText", { text: "hoàn ứng" });
  await click("Tìm");
  await waitFor(`[...document.querySelectorAll('[aria-level="2"]')].some((el) => el.innerText.includes('6. Công tác phí'))`, "mục 6 của sổ tay");
  await settle();
  const policy = await page(`({ cite: document.querySelector('.nb-cite')?.innerText.trim(), overflow: __nb.overflow() })`);
  check(
    "điện thoại: hỏi “hoàn ứng” mở đúng mục 6, ghi nguồn",
    policy.cite === "Nguồn “so-tay-nhan-vien-mau.pdf”, trang 2, mục “6. Công tác phí và hoàn ứng chi phí”",
    policy.cite,
  );
  check("điện thoại: trang trả lời không tràn ngang", policy.overflow <= 0, policy.overflow);
  await shot("dien-thoai-3-tra-quy-dinh");

  // Hỏi như khi nói chuyện, gõ không dấu: câu trả lời nằm trong một thẻ đứng trên cùng.
  await page(`(() => { const input = document.querySelector('[data-testid="stForm"] input[type="text"]'); input.focus(); input.select(); return true; })()`);
  await send("Input.insertText", { text: "mat khau phai dai bao nhieu ky tu" });
  await click("Tìm");
  await waitFor(`!!document.querySelector('.nb-hit-best')`, "thẻ trả lời");
  await settle();
  const answer = await page(`(() => {
    const best = document.querySelector('.nb-hit-best');
    return {
      text: best.innerText.split(/\\s+/).join(' '),
      searched: document.querySelector('.nb-corrected')?.innerText.trim(),
      width: Math.round(__nb.box(best).width),
      form: Math.round(__nb.box(document.querySelector('[data-testid="stForm"]')).width),
      cite: document.querySelector('.nb-cite')?.innerText.trim(),
      overflow: __nb.overflow(),
    };
  })()`);
  check("điện thoại: câu hỏi không dấu ra đúng quy định", /ít nhất 12 ký tự/.test(answer.text), answer.text);
  check("điện thoại: nói rõ đã hiểu câu gõ thành gì", answer.searched === "Đã tìm: mật khẩu phải dài bao nhiêu ký tự", answer.searched);
  check("điện thoại: thẻ trả lời rộng bằng hàng tìm kiếm", Math.abs(answer.width - answer.form) <= 2, answer);
  check("điện thoại: câu trả lời ghi nguồn", /trang 2, mục “7\. Bảo mật thông tin”$/.test(answer.cite || ""), answer.cite);
  check("điện thoại: thẻ trả lời không tràn ngang", answer.overflow <= 0, answer.overflow);
  await shot("dien-thoai-4-hoi-khong-dau");
}

// Ảnh trong README và docs/: tên tệp, tài liệu mẫu, câu hỏi, chiều cao trang.
const DOC_SHOTS = [
  ["01-man-hinh-chao", null, null, 750],
  ["02-xem-mot-muc", "Bài giảng tìm kiếm nhị phân", "4. Giả mã", 750],
  ["03-tim-theo-noi-dung", "Sổ tay nhân viên (công ty hư cấu)", "tien an khi di cong tac la bao nhieu", 750],
  ["04-tra-quy-dinh", "Sổ tay nhân viên (công ty hư cấu)", "hoàn ứng", 895],
  ["05-noi-ro-khi-khong-chac", "Sổ tay nhân viên (công ty hư cấu)", "công ty có chỗ gửi xe miễn phí không", 750],
];

async function docsShots() {
  mkdirSync(DOCS, { recursive: true });
  for (const [name, sample, question, height] of DOC_SHOTS) {
    await send("Emulation.setDeviceMetricsOverride", { width: 1200, height, deviceScaleFactor: 1.5, mobile: false });
    await open(BASE);
    if (sample) {
      await click(sample);
      await waitFor(`!!document.querySelector('[data-testid="stForm"] input[type="text"]')`, "ô hỏi");
      await waitFor(`!document.body.innerText.includes("Đang đọc tài liệu")`, "đọc xong tài liệu theo nghĩa");
      await settle();
      await page(`(() => { document.querySelector('[data-testid="stForm"] input[type="text"]').focus(); return true; })()`);
      await send("Input.insertText", { text: question });
      await click("Tìm");
      await waitFor(`!!document.querySelector('.nb-hit, .nb-prose')`, question);
    }
    await page(`(() => { document.activeElement?.blur(); return true; })()`);
    await settle(1500);
    const { data } = await send("Page.captureScreenshot", { format: "jpeg", quality: 84 });
    writeFileSync(join(DOCS, `${name}.jpg`), Buffer.from(data, "base64"));
    console.log(join(DOCS, `${name}.jpg`));
  }
}

try {
  await page("1"); // trang trống đã sẵn sàng
  await send("Page.enable");
  await send("Runtime.enable");
  if (DOCS) {
    await docsShots();
  } else {
    await desktop();
    await phone();
  }
} catch (error) {
  failures += 1;
  console.log(`✗ dừng giữa chừng: ${error.message}`);
  await shot("loi").catch(() => {});
} finally {
  socket.close();
  chrome.kill();
  await sleep(500);
  rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}

if (!DOCS || failures) console.log(failures ? `\n${failures} điều kiểm tra SAI.` : "\nMọi điều kiểm tra đều đạt.");
process.exit(failures ? 1 : 0);
