const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  try {
    const p = await browser.newPage({ viewport: { width: 1440, height: 940 } });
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
    await p.goto("http://127.0.0.1:18081");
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
    await button("借阅与归还");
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
    await row.getByText("已归还", { exact: true }).waitFor();
    await p.screenshot({ path: "reports/reader-history.png" });
    await button("罚款管理");
    await p.screenshot({ path: "reports/reader-fines.png" });
    if (errors.length) throw Error(errors.join("\n"));
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
