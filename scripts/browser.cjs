const assert = require("node:assert/strict");
const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  try {
    const p = await browser.newPage({ viewport: { width: 1440, height: 940 }, colorScheme: "dark", reducedMotion: "no-preference" });
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    async function button(label) {
      await p.getByRole("button", { name: label, exact: true }).click();
    }
    async function login(name, pw) {
      await p.getByLabel("登录账号").fill(name);
      await p.getByLabel("密码", { exact: true }).fill(pw);
      await button("登录");
      await p.getByRole("heading", { name: "书目目录" }).waitFor();
    }
    async function confirm(action, row) {
      await row.getByRole("button", { name: action, exact: true }).click();
      await p
        .getByRole("dialog")
        .getByRole("button", { name: "确认", exact: true })
        .click();
      await p.getByRole("dialog").waitFor({ state: "hidden" });
    }
    async function expectTheme(theme) {
      await p.waitForFunction((value) => document.documentElement.dataset.theme === value, theme);
      assert.equal(await p.locator("html").evaluate((element) => getComputedStyle(element).colorScheme), theme);
      const background = await p.locator("body").evaluate((element) => getComputedStyle(element).backgroundColor);
      assert.equal(background, theme === "dark" ? "rgb(17, 21, 19)" : "rgb(243, 244, 237)");
    }
    async function selectTheme(label) {
      await p.locator(".theme-picker summary").click();
      await p.getByRole("group", { name: "显示主题" }).getByRole("button", { name: label, exact: true }).click();
    }
    await p.goto("http://127.0.0.1:18081");
    await expectTheme("dark");
    await p.emulateMedia({ colorScheme: "light" });
    await expectTheme("light");
    await selectTheme("深色");
    await expectTheme("dark");
    await p.reload();
    await expectTheme("dark");
    await p.emulateMedia({ colorScheme: "dark" });
    await p.emulateMedia({ colorScheme: "light" });
    await expectTheme("dark");
    await login("reader2", process.env.TEST_READER);
    await button("馆藏册");
    await p.getByRole("textbox", { name: "关键词" }).fill("LIB-008");
    await button("查询");
    await confirm("申请借阅", p.locator("tr").filter({ hasText: "LIB-008" }));
    await button("退出");
    await login("admin", "123456");
    await p.reload();
    await p.getByRole("heading", { name: "书目目录" }).waitFor();
    await p.getByRole("button", { name: "新增书目", exact: true }).waitFor();
    async function checkList(action, pageNumber, kind = "copies") {
      const [response] = await Promise.all([
        p.waitForResponse((res) => {
          const url = new URL(res.url());
          return url.pathname === "/api/list/" + kind &&
            url.searchParams.get("page") === String(pageNumber);
        }),
        action(),
      ]);
      assert.ok(response.ok());
      const ids = (await response.json()).map((item) => item.id);
      assert.ok(ids.length);
      assert.deepEqual(ids, [...ids].sort((a, b) => a - b));
      await p.waitForFunction(({ kind, ids }) => {
        const page = document.querySelector(`main[data-page="${kind}"]:not([inert])`);
        if (!page) return false;
        const displayed = [...page.querySelectorAll("tbody tr td:first-child")]
          .map((cell) => Number(cell.textContent));
        return JSON.stringify(displayed) === JSON.stringify(ids);
      }, { kind, ids });
      return ids;
    }
    const lists = {
      books: "书目目录",
      readers: "读者档案",
      categories: "图书分类",
      loans: "借阅与归还",
      fines: "罚款管理",
      changes: "罚款更正记录",
      copies: "馆藏册",
    };
    async function checkAllLists() {
      for (const [kind, label] of Object.entries(lists)) {
        await checkList(() => button(label), 1, kind);
      }
    }
    async function searchLoans() {
      await p.getByRole("textbox", { name: "关键词" }).fill("LIB-008");
      await checkList(() => button("查询"), 1, "loans");
    }
    await p.evaluate(() => {
      window.pageTransitions = [];
      function recordTransition(event) {
        const target = event.target;
        if (!target.matches("main[data-page]") || event.propertyName !== "opacity") return;
        // Vue can remove the outgoing node before its transitionend reaches document.
        if (target.inert === (event.type === "transitionrun")) {
          window.pageTransitions.push({ page: target.dataset.page, inert: target.inert });
        }
      }
      document.addEventListener("transitionrun", recordTransition, true);
      document.addEventListener("transitionend", recordTransition, true);
    });
    await checkList(() => button("馆藏册"), 1);
    await p.waitForFunction(() => window.pageTransitions.some((event) => event.page === "copies" && !event.inert));
    assert.deepEqual(await p.evaluate(() => window.pageTransitions), [
      { page: "books", inert: true },
      { page: "copies", inert: false },
    ]);
    await p.evaluate(() => { window.pageTransitions.length = 0; });
    await p.emulateMedia({ reducedMotion: "reduce" });
    await checkList(() => button("借阅与归还"), 1, "loans");
    await p.waitForFunction(() => !document.querySelector(".workspace-page-enter-active, .workspace-page-leave-active"));
    assert.deepEqual(await p.evaluate(() => window.pageTransitions), []);
    await p.emulateMedia({ reducedMotion: "no-preference" });
    await checkAllLists();
    await p.getByRole("textbox", { name: "关键词" }).fill("PERF");
    await p.getByRole("combobox", { name: "状态" }).selectOption("OUT");
    const first = await checkList(() => button("查询"), 1);
    // Typing a new query must not change the filter used by pagination.
    await p.getByRole("textbox", { name: "关键词" }).fill("NOT-SUBMITTED");
    const second = await checkList(() => button("下一页"), 2);
    assert.equal(first.length, 20);
    assert.equal(second.length, 1);
    assert.ok(first.at(-1) < second[0]);
    assert.deepEqual(await checkList(() => button("上一页"), 1), first);
    await button("借阅与归还");
    await expectTheme("dark");
    await selectTheme("浅色");
    await p.emulateMedia({ colorScheme: "dark" });
    await expectTheme("light");
    await selectTheme("跟随系统");
    await expectTheme("dark");
    await searchLoans();
    let row = p.locator("tr").filter({ hasText: "LIB-008" }).first();
    await confirm("确认借出", row);
    await button("按条码归还");
    await p.getByRole("dialog").getByLabel("馆藏条码").fill("LIB-008");
    await p
      .getByRole("dialog")
      .getByRole("button", { name: "确认", exact: true })
      .click();
    await p
      .getByRole("dialog")
      .getByText(/R002.*应还日/)
      .waitFor();
    await p
      .getByRole("dialog")
      .getByRole("button", { name: "确认", exact: true })
      .click();
    await p.getByRole("dialog").waitFor({ state: "hidden" });
    await button("退出");
    await login("reader2", process.env.TEST_READER);
    await button("借阅与归还");
    await searchLoans();
    await row.getByText("已归还", { exact: true }).waitFor();
    await p.emulateMedia({ colorScheme: "light" });
    await expectTheme("light");
    await p.screenshot({ path: "reports/reader-history.png" });
    await checkList(() => button("罚款管理"), 1, "fines");
    await p.waitForFunction(() => !document.querySelector(".workspace-page-enter-active"));
    await p.screenshot({ path: "reports/reader-fines.png" });
    await checkAllLists();
    if (errors.length) throw Error(errors.join("\n"));
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
