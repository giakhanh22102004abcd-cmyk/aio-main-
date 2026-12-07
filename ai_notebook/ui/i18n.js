// Việt hoá phần chữ tiếng Anh còn sót lại trong giao diện gốc của Streamlit.
//
// Streamlit 1.35 không cho đổi chữ của ô tải tệp ("Drag and drop files here",
// "Browse files", các thông báo lỗi) và lời nhắc "Press Enter to submit form".
// Đoạn mã này chạy trong trang chính (i18n.py chèn nó vào qua một iframe cùng
// nguồn) và thay chữ ngay trong DOM — trình đọc màn hình vì thế đọc đúng tiếng
// Việt, khác với cách chỉ che chữ bằng CSS.
//
// Nhãn tiếng Việt nằm ở window.__nbLabels (do i18n.py đặt, lấy từ cấu hình).
// Chỉ đổi giá trị của các nút chữ (text node) mà React đã tạo, không thay nút,
// để React vẫn cập nhật được chúng như bình thường.
(function () {
  "use strict";

  const UPLOADER_ERRORS = [
    [/^File must be .* or smaller\.$/, "tooLarge"],
    [/ files are not allowed\.$/, "wrongType"],
    [/^File size is too small\.$/, "tooSmall"],
    [/^Only one file is allowed\.$/, "oneFile"],
    [/^Unexpected error/, "failed"],
  ];

  function textNodes(element) {
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    return nodes;
  }

  // Đặt chữ của phần tử thành `text`: nút chữ đầu tiên giữ chữ mới, các nút sau để trống.
  function setText(element, text) {
    if (!element || !text || element.textContent === text) return;
    const nodes = textNodes(element);
    if (!nodes.length) {
      element.textContent = text;
      return;
    }
    nodes[0].nodeValue = text;
    for (const node of nodes.slice(1)) node.nodeValue = "";
  }

  function each(selector, callback) {
    for (const element of document.querySelectorAll(selector)) callback(element);
  }

  function translate() {
    const labels = window.__nbLabels;
    if (!labels) return;

    each('[data-testid="stFileUploaderDropzoneInstructions"] > div > span', (title) =>
      setText(title, labels.title),
    );
    each('[data-testid="stFileUploaderDropzoneInstructions"] > div > small', (limit) =>
      setText(limit, labels.limit),
    );
    each('[data-testid="stFileUploaderDropzone"] button', (button) => {
      if (button.textContent.trim() === "Browse files") setText(button, labels.browse);
    });
    each('[data-testid="stFileUploaderFileErrorMessage"]', (error) => {
      const message = error.textContent.trim();
      const rule = UPLOADER_ERRORS.find(([pattern]) => pattern.test(message));
      if (rule) setText(error, labels[rule[1]]);
    });
    each('[data-testid="stFileUploaderFile"]', (file) => {
      const name = file.querySelector('[data-testid="stFileUploaderFileName"]');
      const remove = file.querySelector('[data-testid="stFileUploaderDeleteBtn"] button');
      if (!name || !remove) return;
      const label = labels.remove.replace("{name}", name.textContent);
      if (remove.getAttribute("aria-label") !== label) remove.setAttribute("aria-label", label);
    });
    each('[data-testid="stPagination"] small', (pager) => {
      const match = /^Showing page (\d+) of (\d+)$/.exec(pager.textContent.trim());
      if (match) setText(pager, labels.page.replace("{page}", match[1]).replace("{pages}", match[2]));
    });
    each('[data-testid="InputInstructions"]', (hint) => {
      if (/^Press Enter to /.test(hint.textContent.trim())) setText(hint, labels.enter);
    });
  }

  // Streamlit vẽ lại trang sau mỗi thao tác: dịch lại ngay trước khung hình kế
  // tiếp (requestAnimationFrame), nên chữ tiếng Anh không kịp hiện ra.
  let queued = false;
  function schedule() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => {
      queued = false;
      translate();
    });
  }

  window.__nbTranslate = translate;
  new MutationObserver(schedule).observe(document.body, {
    childList: true,
    subtree: true,
    characterData: true,
  });
  translate();
})();
